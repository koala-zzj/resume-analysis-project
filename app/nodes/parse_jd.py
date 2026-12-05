"""JD analysis agent: free text -> structured job profile."""

from __future__ import annotations

from ..prompts import JD_SYSTEM, jd_user_prompt
from ..schemas import JDProfile
from ..state import AgentState
from .common import GraphDeps


def parse_jd(state: AgentState, deps: GraphDeps) -> dict:
    text = (state.get("job_description") or "").strip()
    if not text:
        raise ValueError("岗位描述为空，无法解析")

    profile = deps.llm.structured(
        schema=JDProfile,
        system=JD_SYSTEM,
        user=jd_user_prompt(text),
    )
    if not profile.job_title.strip():
        profile.job_title = "未命名岗位"

    return {
        "jd_parsed": profile.model_dump(),
        "_summary": f"{profile.job_title}｜必备 {len(profile.required_skills)} 项｜关键词 {len(profile.keywords)} 个",
    }