"""Terminal node: freeze the current state into a FinalReport."""

from __future__ import annotations

from ..report import build_report
from ..state import AgentState
from .common import GraphDeps


def finalize(state: AgentState, deps: GraphDeps) -> dict:
    report = build_report(state)
    return {
        "final_output": report.to_dict(),
        "status": report.status,
        "_summary": f"{report.status}｜匹配度 {report.match_score}｜返工 {report.revision_count} 次",
    }