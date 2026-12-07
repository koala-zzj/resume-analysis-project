"""Resume agent: extracted text -> structured resume profile."""

from __future__ import annotations

import re

from ..prompts import RESUME_SYSTEM, resume_user_prompt
from ..schemas import ResumeProfile
from ..state import AgentState
from .common import GraphDeps


def _readable_ratio(text: str) -> float:
    compact = re.sub(r"\s+", "", text)
    if not compact:
        return 0.0
    usable = sum(
        1 for char in compact if char.isalnum() or "\u4e00" <= char <= "\u9fff"
    )
    return usable / len(compact)


def parse_resume(state: AgentState, deps: GraphDeps) -> dict:
    text = (state.get("resume_text") or "").strip()
    if len(text) < 30:
        raise ValueError(
            f"简历内容过短（已读取 {len(text)} 字），请检查 PDF 是否为扫描件、"
            "文本层是否缺失，或直接粘贴简历文本"
        )
    if _readable_ratio(text) < 0.35:
        raise ValueError(
            f"简历文本可读性过低（已读取 {len(text)} 字），"
            "可能是扫描件、图片或编码不支持；请粘贴文本或上传可复制文本的 PDF"
        )

    profile = deps.llm.structured(
        schema=ResumeProfile,
        system=RESUME_SYSTEM,
        user=resume_user_prompt(text),
    )
    if not (profile.experiences or profile.projects or profile.skills):
        raise ValueError(
            f"未能从简历中抽取到经历或技能（已读取 {len(text)} 字）。"
            "请确认文件是可复制的文本型 PDF/Word，而不是扫描件；"
            "也可以直接把简历文字粘贴到输入框"
        )

    return {
        "resume_parsed": profile.model_dump(),
        "_summary": f"{profile.name or '候选人'}｜{len(profile.experiences)} 段经历｜{len(profile.skills)} 项技能",
    }