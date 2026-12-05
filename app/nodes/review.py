"""Quality gate: hybrid deterministic + LLM review.

Mechanical categories are owned by :mod:`app.review.rules`; the LLM only adds
findings for categories the rules did not cover. This keeps the report free of
duplicate complaints and prevents a hallucinated "missing keyword" from
blocking an otherwise correct draft.
"""

from __future__ import annotations

from ..prompts import REVIEW_SYSTEM, review_user_prompt
from ..review.rules import run_rule_checks, score_from_issues
from ..schemas import (
    JDProfile,
    OptimizedResume,
    ResumeProfile,
    ReviewFeedback,
)
from ..state import AgentState
from .common import GraphDeps

MAX_ISSUES = 16


def review(state: AgentState, deps: GraphDeps) -> dict:
    jd = JDProfile.model_validate(state["jd_parsed"])
    resume = ResumeProfile.model_validate(state["resume_parsed"])
    optimized = OptimizedResume.model_validate(state["optimized"])

    llm_feedback = deps.llm.structured(
        schema=ReviewFeedback,
        system=REVIEW_SYSTEM,
        user=review_user_prompt(
            jd.model_dump(),
            resume.model_dump(),
            optimized.model_dump(),
            state.get("resume_text", ""),
        ),
    )

    rule_issues = run_rule_checks(
        jd,
        resume,
        optimized,
        state.get("resume_text", ""),
    )
    covered = {issue.category for issue in rule_issues}
    extra = [issue for issue in llm_feedback.issues if issue.category not in covered]

    issues = sorted(
        [*rule_issues, *extra],
        key=lambda issue: issue.severity != "blocker",
    )[:MAX_ISSUES]

    blockers = [issue for issue in issues if issue.severity == "blocker"]
    verdict = "revise" if blockers else "pass"
    score = score_from_issues(issues)

    if verdict == "revise":
        summary = (
            f"退回重写：{len(blockers)} 个阻塞问题，共 {len(issues)} 条意见。"
            f"{llm_feedback.summary}"
        )
    else:
        summary = f"通过质检：{len(issues)} 条非阻塞建议。{llm_feedback.summary}"

    merged = ReviewFeedback(
        verdict=verdict,
        score=score,
        issues=issues,
        summary=summary.strip(),
    )

    return {
        "review_feedback": merged.model_dump(),
        "_summary": f"{verdict}｜{score} 分｜阻塞 {len(blockers)} / 提示 {len(issues) - len(blockers)}",
    }