"""Writing agent: rewrite bullets, cover letter and interview prep.

Two details make the revision loop correct:

* ``review_feedback`` is cleared on every write, so the supervisor can tell a
  freshly written draft from one that still needs a review;
* ``revision_count`` only increments when there *was* feedback, i.e. when this
  call is a rework rather than the first draft.
"""

from __future__ import annotations

from ..prompts import OPTIMIZE_SYSTEM, optimize_user_prompt
from ..schemas import JDProfile, MatchResult, OptimizedResume, ResumeProfile
from ..state import AgentState
from .common import GraphDeps


def optimize(state: AgentState, deps: GraphDeps) -> dict:
    jd = JDProfile.model_validate(state["jd_parsed"])
    resume = ResumeProfile.model_validate(state["resume_parsed"])
    match = MatchResult.model_validate(state["match_result"])
    previous = state.get("review_feedback")

    revisions = int(state.get("revision_count") or 0)
    if previous:
        revisions += 1

    result = deps.llm.structured(
        schema=OptimizedResume,
        system=OPTIMIZE_SYSTEM,
        user=optimize_user_prompt(
            jd.model_dump(),
            resume.model_dump(),
            match.model_dump(),
            previous,
        ),
    )

    return {
        "optimized": result.model_dump(),
        "revision_count": revisions,
        "review_feedback": None,
        "_summary": f"第 {revisions + 1} 版｜{len(result.optimized_bullets)} 条 bullet",
    }