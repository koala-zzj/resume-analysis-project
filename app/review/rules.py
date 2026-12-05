"""Deterministic quality checks.

The reviewer is a hybrid: these rules own every mechanical check (keyword
coverage, fabricated numbers, quantification, ATS hygiene), the LLM only adds
semantic judgement. That split matters for three reasons:

* rules are fast, free and reproducible;
* an LLM cannot be trusted to notice that "300%" never appeared in the source;
* it gives the project a measurable unit-test surface.
"""

from __future__ import annotations

import re

from ..schemas import (
    JDProfile,
    OptimizedResume,
    ResumeProfile,
    ReviewIssue,
)

WEAK_VERBS = ("负责", "参与", "协助", "配合", "帮助")
MAX_BULLET_CHARS = 220
MAX_GAP_WARNINGS = 5


def _mentions(haystack: str, needle: str) -> bool:
    """Case-insensitive keyword test with word boundaries for short ASCII terms."""
    hay = (haystack or "").lower()
    term = (needle or "").strip().lower()
    if not term:
        return False
    if re.fullmatch(r"[a-z0-9+#._-]{1,4}", term):
        pattern = rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])"
        return re.search(pattern, hay) is not None
    return term in hay


def _resume_evidence(resume: ResumeProfile, resume_text: str) -> str:
    parts: list[str] = [resume_text or "", " ".join(resume.skills)]
    for exp in resume.experiences:
        parts.extend(exp.responsibilities)
        parts.extend(exp.achievements)
        parts.extend(exp.tech_stack)
    for project in resume.projects:
        if project.description:
            parts.append(project.description)
        parts.extend(project.highlights)
        parts.extend(project.tech_stack)
    return "\n".join(parts)


def _optimized_resume_text(optimized: OptimizedResume) -> str:
    parts = [optimized.summary]
    parts.extend(bullet.optimized for bullet in optimized.optimized_bullets)
    return "\n".join(part for part in parts if part)


def _numbers(text: str) -> set[str]:
    cleaned = (text or "").replace(",", "").replace("，", "")
    return set(re.findall(r"\d+(?:\.\d+)?", cleaned))


def _dedupe(issues: list[ReviewIssue]) -> list[ReviewIssue]:
    seen: set[tuple[str, str]] = set()
    result: list[ReviewIssue] = []
    for issue in issues:
        key = (issue.category, re.sub(r"\s+", "", issue.detail)[:60])
        if key in seen:
            continue
        seen.add(key)
        result.append(issue)
    return result


def run_rule_checks(
    jd: JDProfile,
    resume: ResumeProfile,
    optimized: OptimizedResume,
    resume_text: str = "",
) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    evidence = _resume_evidence(resume, resume_text)
    optimized_text = _optimized_resume_text(optimized)

    # 1) keyword coverage -------------------------------------------------- #
    gap_warnings = 0
    seen_keywords: set[str] = set()
    for keyword in [*jd.required_skills, *jd.keywords]:
        normalized = re.sub(r"\s+", "", keyword or "").lower()
        if not normalized or normalized in seen_keywords:
            continue
        seen_keywords.add(normalized)

        supported = _mentions(evidence, keyword)
        present = _mentions(optimized_text, keyword)

        if supported and not present:
            issues.append(
                ReviewIssue(
                    severity="blocker",
                    category="missing_keyword",
                    detail=f"简历有「{keyword}」的相关依据，但优化稿完全没提到。",
                    suggestion=f"在对应经历中补回「{keyword}」，保持事实不变。",
                )
            )
        elif not supported and present:
            issues.append(
                ReviewIssue(
                    severity="warning",
                    category="consistency",
                    detail=f"优化稿出现「{keyword}」，但原始简历找不到依据。",
                    suggestion="确认该技能真实可用，否则删除或改为可迁移能力。",
                )
            )
        elif not supported and gap_warnings < MAX_GAP_WARNINGS:
            gap_warnings += 1
            issues.append(
                ReviewIssue(
                    severity="warning",
                    category="missing_keyword",
                    detail=f"JD 要求「{keyword}」，简历未体现。",
                    suggestion="这是能力缺口：补充真实项目经历，或在面试中准备迁移方案。",
                )
            )

    # 2) fabricated numbers ------------------------------------------------ #
    allowed_numbers = _numbers(evidence)
    scan_targets = [("summary", optimized.summary)]
    scan_targets.extend(
        (f"bullet {index + 1}", bullet.optimized)
        for index, bullet in enumerate(optimized.optimized_bullets)
    )
    for label, text in scan_targets:
        extra = _numbers(text) - allowed_numbers
        if extra:
            issues.append(
                ReviewIssue(
                    severity="blocker",
                    category="fabrication",
                    detail=f"{label} 包含简历中不存在的数字：{', '.join(sorted(extra))}。",
                    suggestion="删除或替换为简历中已有的真实数据，禁止估算后写成精确值。",
                )
            )

    # 3) quantification / weak verbs / ATS hygiene ------------------------- #
    for index, bullet in enumerate(optimized.optimized_bullets):
        text = bullet.optimized.strip()
        label = f"bullet {index + 1}"
        if not re.search(r"\d", text):
            issues.append(
                ReviewIssue(
                    severity="warning",
                    category="no_metric",
                    detail=f"{label} 没有量化结果：「{text[:40]}…」",
                    suggestion="补充规模、耗时、金额、比例等真实指标；没有指标就写清影响范围。",
                )
            )
        if text.startswith(WEAK_VERBS):
            issues.append(
                ReviewIssue(
                    severity="warning",
                    category="tone",
                    detail=f"{label} 以弱动词开头：「{text[:20]}…」",
                    suggestion="改成主导 / 设计 / 重构 / 搭建 / 交付等强动词。",
                )
            )
        if len(text) > MAX_BULLET_CHARS:
            issues.append(
                ReviewIssue(
                    severity="warning",
                    category="ats_format",
                    detail=f"{label} 过长（{len(text)} 字），ATS 与 HR 都难以扫读。",
                    suggestion="压到 2 行以内，一条 bullet 只讲一个成果。",
                )
            )

    if len(optimized.optimized_bullets) < 3:
        issues.append(
            ReviewIssue(
                severity="warning",
                category="ats_format",
                detail="优化稿 bullet 少于 3 条，信息量不足。",
                suggestion="至少覆盖 3 段核心经历或项目。",
            )
        )

    if "我" in optimized_text:
        issues.append(
            ReviewIssue(
                severity="warning",
                category="tone",
                detail="简历正文出现第一人称「我」。",
                suggestion="简历默认省略主语，直接以动词开头。",
            )
        )

    return _dedupe(issues)


def score_from_issues(issues: list[ReviewIssue]) -> int:
    blockers = sum(1 for issue in issues if issue.severity == "blocker")
    warnings = len(issues) - blockers
    return max(0, min(100, 100 - 18 * blockers - 4 * warnings))