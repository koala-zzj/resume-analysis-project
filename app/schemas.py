"""Pydantic contracts shared by all agents.

These models are both the LLM output contract (the JSON schema is injected
into every prompt) and the internal data format written to ``AgentState``.
Keeping one definition for both removes a whole class of drift bugs.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Contract(BaseModel):
    """Tolerant about extra keys, strict about the declared ones."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


# --------------------------------------------------------------------------- #
# JD / resume profiles
# --------------------------------------------------------------------------- #
class JDProfile(Contract):
    job_title: str = Field(description="岗位名称，例如：高级后端工程师")
    company: str | None = Field(default=None, description="公司名，未知则留空")
    seniority: str | None = Field(default=None, description="级别，例如：高级 / 3-5 年")
    required_skills: list[str] = Field(default_factory=list, description="硬性必备技能")
    preferred_skills: list[str] = Field(default_factory=list, description="加分项技能")
    responsibilities: list[str] = Field(default_factory=list, description="核心职责")
    keywords: list[str] = Field(default_factory=list, description="ATS 关键词，含同义词")
    years_experience: int | None = Field(default=None, description="要求的最低工作年限")


class EducationItem(Contract):
    school: str = Field(description="学校")
    degree: str | None = Field(default=None, description="学历，例如：本科")
    major: str | None = Field(default=None, description="专业")
    start: str | None = Field(default=None, description="开始时间 YYYY.MM")
    end: str | None = Field(default=None, description="结束时间 YYYY.MM")
    highlights: list[str] = Field(default_factory=list, description="GPA、奖项、课程等")


class ExperienceItem(Contract):
    company: str = Field(description="公司")
    title: str | None = Field(default=None, description="职位")
    start: str | None = Field(default=None, description="开始时间")
    end: str | None = Field(default=None, description="结束时间")
    responsibilities: list[str] = Field(default_factory=list, description="职责描述")
    achievements: list[str] = Field(default_factory=list, description="带数据的成果")
    tech_stack: list[str] = Field(default_factory=list, description="用到的技术")


class ProjectItem(Contract):
    name: str = Field(description="项目名")
    role: str | None = Field(default=None, description="角色")
    description: str | None = Field(default=None, description="一句话项目简介")
    highlights: list[str] = Field(default_factory=list, description="项目亮点/成果")
    tech_stack: list[str] = Field(default_factory=list, description="技术栈")


class ResumeProfile(Contract):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    summary: str | None = Field(default=None, description="原简历的自我评价")
    education: list[EducationItem] = Field(default_factory=list)
    experiences: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Matching
# --------------------------------------------------------------------------- #
class ScoreBreakdown(Contract):
    """Four weighted dimensions; the total is always recomputed in code."""

    skill_coverage: int = Field(default=0, description="技能覆盖 0-40")
    experience_relevance: int = Field(default=0, description="经验相关度 0-30")
    project_evidence: int = Field(default=0, description="项目佐证 0-20")
    education_fit: int = Field(default=0, description="学历/专业匹配 0-10")

    @property
    def total(self) -> int:
        parts = (
            max(0, min(40, int(self.skill_coverage))),
            max(0, min(30, int(self.experience_relevance))),
            max(0, min(20, int(self.project_evidence))),
            max(0, min(10, int(self.education_fit))),
        )
        return max(0, min(100, sum(parts)))

    def normalized(self) -> dict[str, int]:
        return {
            "skill_coverage": max(0, min(40, int(self.skill_coverage))),
            "experience_relevance": max(0, min(30, int(self.experience_relevance))),
            "project_evidence": max(0, min(20, int(self.project_evidence))),
            "education_fit": max(0, min(10, int(self.education_fit))),
        }


class MatchResult(Contract):
    match_score: int = Field(default=0, ge=0, le=100, description="总分 0-100")
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    partial_skills: list[str] = Field(default_factory=list, description="部分匹配/可迁移技能")
    gap_analysis: str = Field(default="", description="差距说明，必须引用简历事实")
    score_breakdown: ScoreBreakdown = Field(default_factory=ScoreBreakdown)
    recommendations: list[str] = Field(default_factory=list, description="提升建议")

    @model_validator(mode="after")
    def _sync_total(self) -> "MatchResult":
        """Never trust an LLM-arithmetic total: derive it from the rubric."""
        total = self.score_breakdown.total
        if total > 0:
            self.match_score = total
        return self

    @model_validator(mode="after")
    def _dedupe_skills(self) -> "MatchResult":
        """The same skill often appears in two lists; keep the more conservative one.

        LLMs like to put "Docker" in both matched and partial, or put a skill in
        missing while also claiming it matched. Priority: missing > partial > matched.
        Parenthetical evidence (``Docker（仅容器化）``) is ignored for comparison.
        """
        matched = _dedupe_skill_list(self.matched_skills)
        partial = _dedupe_skill_list(self.partial_skills)
        missing = _dedupe_skill_list(self.missing_skills)
        missing_keys = {_skill_key(item) for item in missing}
        partial_keys = {_skill_key(item) for item in partial}

        self.matched_skills = [
            item
            for item in matched
            if _skill_key(item) not in missing_keys
            and _skill_key(item) not in partial_keys
        ]
        self.partial_skills = [
            item for item in partial if _skill_key(item) not in missing_keys
        ]
        self.missing_skills = missing
        return self


def _skill_key(value: str) -> str:
    """Normalise a skill for cross-list comparison, not for display."""
    text = re.sub(r"[（(][^）)]*[）)]", "", value)
    return re.sub(r"[\s·•,，/]+", "", text).strip().lower()


def _dedupe_skill_list(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        name = item.strip()
        key = _skill_key(name)
        if key and key not in seen:
            seen.add(key)
            result.append(name)
    return result


# --------------------------------------------------------------------------- #
# Optimization output
# --------------------------------------------------------------------------- #
class BulletRewrite(Contract):
    source: str = Field(description="原始 bullet，未提供的经历可写空串")
    optimized: str = Field(description="改写后的 bullet，动词开头、结果导向")
    rationale: str = Field(default="", description="改写理由（对应 JD 的哪个要求）")
    keywords_used: list[str] = Field(default_factory=list, description="埋入的 JD 关键词")


class StarOutline(Contract):
    situation: str = Field(default="", description="S 背景")
    task: str = Field(default="", description="T 任务")
    action: str = Field(default="", description="A 行动，突出个人贡献")
    result: str = Field(default="", description="R 结果，必须引用简历中的真实数据")


class InterviewQuestion(Contract):
    question: str = Field(description="面试问题")
    category: str = Field(default="行为", description="行为 / 技术 / 岗位理解 / 反问")
    why_asked: str = Field(default="", description="面试官想考察什么")
    star: StarOutline = Field(default_factory=StarOutline)
    tips: list[str] = Field(default_factory=list, description="回答提示")


class OptimizedResume(Contract):
    summary: str = Field(default="", description="重写后的个人简介，3 行以内")
    optimized_bullets: list[BulletRewrite] = Field(default_factory=list)
    cover_letter: str = Field(default="", description="求职信，400 字以内")
    interview_questions: list[InterviewQuestion] = Field(default_factory=list)
    keywords_added: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Review
# --------------------------------------------------------------------------- #
class ReviewIssue(Contract):
    severity: Literal["blocker", "warning"] = Field(default="warning")
    category: Literal[
        "missing_keyword",
        "fabrication",
        "no_metric",
        "ats_format",
        "tone",
        "consistency",
        "other",
    ] = Field(default="other")
    detail: str = Field(default="", description="问题描述，引用具体文本")
    suggestion: str = Field(default="", description="可执行的修改建议")

    @field_validator("severity", mode="before")
    @classmethod
    def _norm_severity(cls, value: object) -> str:
        text = str(value or "").strip().lower()
        return "blocker" if text in {"blocker", "error", "high", "严重", "阻塞"} else "warning"


class ReviewFeedback(Contract):
    verdict: Literal["pass", "revise"] = Field(default="revise")
    score: int = Field(default=0, ge=0, le=100)
    issues: list[ReviewIssue] = Field(default_factory=list)
    summary: str = Field(default="")

    @field_validator("verdict", mode="before")
    @classmethod
    def _norm_verdict(cls, value: object) -> str:
        text = str(value or "").strip().lower()
        return "pass" if text in {"pass", "passed", "ok", "approve", "通过"} else "revise"

    @property
    def blockers(self) -> list[ReviewIssue]:
        return [issue for issue in self.issues if issue.severity == "blocker"]


# --------------------------------------------------------------------------- #
# Final artifact
# --------------------------------------------------------------------------- #
FinalStatus = Literal["completed", "needs_attention", "awaiting_approval", "failed"]


class FinalReport(Contract):
    run_id: str
    status: FinalStatus = "completed"
    job_title: str | None = None
    company: str | None = None
    job: JDProfile | None = None
    resume: ResumeProfile | None = None
    match: MatchResult | None = None
    optimized: OptimizedResume | None = None
    review: ReviewFeedback | None = None
    revision_count: int = 0
    errors: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def match_score(self) -> int:
        return self.match.match_score if self.match else 0

    def to_dict(self) -> dict:
        return self.model_dump(mode="json")