"""Resume agent: extracted text -> structured resume profile."""

from __future__ import annotations

from ..prompts import RESUME_SYSTEM, resume_user_prompt
from ..schemas import ResumeProfile
from ..state import AgentState
from .common import GraphDeps


def parse_resume(state: AgentState, deps: GraphDeps) -> dict:
    text = (state.get("resume_text") or "").strip()
    if len(text) < 30:
        raise ValueError("简历内容过短，请检查 PDF 是否为扫描件或文本层缺失")

    profile = deps.llm.structured(
        schema=ResumeProfile,
        system=RESUME_SYSTEM,
        user=resume_user_prompt(text),
    )
    if not (profile.experiences or profile.projects or profile.skills):
        raise ValueError("未能从简历中抽取到经历或技能，请检查文件内容")

    return {
        "resume_parsed": profile.model_dump(),
        "_summary": f"{profile.name or '候选人'}｜{len(profile.experiences)} 段经历｜{len(profile.skills)} 项技能",
    }