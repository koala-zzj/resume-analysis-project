"""Matching agent: rubric-based score plus skill gap analysis."""

from __future__ import annotations

from ..prompts import MATCH_SYSTEM, match_user_prompt
from ..schemas import JDProfile, MatchResult, ResumeProfile
from ..state import AgentState
from .common import GraphDeps


def match(state: AgentState, deps: GraphDeps) -> dict:
    jd = JDProfile.model_validate(state["jd_parsed"])
    resume = ResumeProfile.model_validate(state["resume_parsed"])

    result = deps.llm.structured(
        schema=MatchResult,
        system=MATCH_SYSTEM,
        user=match_user_prompt(jd.model_dump(), resume.model_dump()),
    )

    return {
        "match_result": result.model_dump(),
        "_summary": (
            f"{result.match_score}/100｜匹配 {len(result.matched_skills)} 项｜"
            f"缺失 {len(result.missing_skills)} 项"
        ),
    }