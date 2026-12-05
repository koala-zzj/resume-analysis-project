"""Assemble the final artifact from whatever the state currently holds.

Kept separate from the graph so the API can build an *awaiting approval*
preview without running ``finalize`` and so tests can assert on reports
without invoking a graph.
"""

from __future__ import annotations

from typing import Any

from .schemas import (
    FinalReport,
    FinalStatus,
    JDProfile,
    MatchResult,
    OptimizedResume,
    ResumeProfile,
    ReviewFeedback,
)


def _validate(model: type, raw: Any):
    if not raw:
        return None
    try:
        return model.model_validate(raw)
    except Exception:  # pragma: no cover - defensive: never fail a report
        return None


def infer_status(state: dict[str, Any]) -> FinalStatus:
    if state.get("status") == "failed":
        return "failed"
    if not all(
        state.get(key)
        for key in ("jd_parsed", "resume_parsed", "match_result", "optimized")
    ):
        return "failed"
    review = state.get("review_feedback") or {}
    if review.get("verdict") != "pass":
        return "needs_attention"
    return "completed"


def build_report(
    state: dict[str, Any],
    *,
    status: FinalStatus | None = None,
) -> FinalReport:
    jd = _validate(JDProfile, state.get("jd_parsed"))
    report = FinalReport(
        run_id=str(state.get("run_id") or "unknown"),
        status=status or infer_status(state),
        job_title=jd.job_title if jd else None,
        company=jd.company if jd else None,
        job=jd,
        resume=_validate(ResumeProfile, state.get("resume_parsed")),
        match=_validate(MatchResult, state.get("match_result")),
        optimized=_validate(OptimizedResume, state.get("optimized")),
        review=_validate(ReviewFeedback, state.get("review_feedback")),
        revision_count=int(state.get("revision_count") or 0),
        errors=list(state.get("errors") or []),
    )
    return report