"""Supervisor: the only node that decides what happens next.

The routing table is intentionally deterministic. An LLM planner sounds
impressive but adds latency, cost and non-determinism for a workflow whose
correct order is fixed by the data dependencies. Keeping the decision here
(and as a pure function) is what makes the loop unit-testable:

    missing artifact        -> run its worker
    review passed           -> finalize
    review failed, budget   -> optimize again (review_feedback cleared by that node)
    review failed, no budget -> finalize (forced delivery, status=needs_attention)
"""

from __future__ import annotations

import time
from typing import Any

from ..state import AgentState
from .common import make_event

WORKERS = ("parse_jd", "parse_resume", "match", "optimize", "review")
NODE_MAP = {name: name for name in (*WORKERS, "finalize")}

_WHY = {
    "parse_jd": "缺少岗位画像",
    "parse_resume": "缺少简历画像",
    "match": "缺少匹配评分",
    "optimize": "等待生成优化稿",
    "review": "等待质量审核",
}


def decide_next(state: AgentState) -> str:
    if state.get("status") == "failed":
        return "finalize"
    if not state.get("jd_parsed"):
        return "parse_jd"
    if not state.get("resume_parsed"):
        return "parse_resume"
    if not state.get("match_result"):
        return "match"
    if not state.get("optimized"):
        return "optimize"

    review = state.get("review_feedback") or {}
    if not review:
        return "review"
    if review.get("verdict") == "pass":
        return "finalize"

    revisions = int(state.get("revision_count") or 0)
    budget = int(state.get("max_revisions") or 0)
    if revisions < budget:
        return "optimize"
    return "finalize"


def _reason(state: AgentState, next_node: str) -> str:
    if next_node != "finalize":
        return _WHY.get(next_node, "")
    if state.get("status") == "failed":
        return "上游节点失败，提前收尾"
    review = state.get("review_feedback") or {}
    if review.get("verdict") == "pass":
        return "审核通过"
    return "达到最大返工次数，强制交付"


def supervisor_node(state: AgentState) -> dict[str, Any]:
    started = time.perf_counter()
    next_node = decide_next(state)
    return {
        "next_node": next_node,
        "trace": [make_event("supervisor", "route", started, f"→ {next_node}（{_reason(state, next_node)}）")],
    }