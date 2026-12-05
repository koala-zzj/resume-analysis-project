"""The single shared state that flows through the LangGraph.

Design notes
------------
* Plain JSON-serialisable dicts (``model_dump()``) instead of pydantic objects,
  so the state can be checkpointed, logged and replayed without custom codecs.
* ``trace`` and ``errors`` use ``operator.add`` reducers, so every node only
  appends its own event and never has to read-modify-write the whole list.
* ``review_feedback`` is deliberately *overwritten* (``None``) by the optimize
  node. That is what makes the supervisor loop terminate: a stale verdict can
  never re-trigger a rewrite.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class TraceEvent(TypedDict, total=False):
    node: str
    status: str
    latency_ms: int
    detail: str
    at: str


class AgentState(TypedDict, total=False):
    # input
    run_id: str
    job_description: str
    resume_text: str

    # artifacts
    jd_parsed: dict[str, Any] | None
    resume_parsed: dict[str, Any] | None
    match_result: dict[str, Any] | None
    optimized: dict[str, Any] | None
    review_feedback: dict[str, Any] | None
    final_output: dict[str, Any] | None

    # control
    next_node: str
    revision_count: int
    max_revisions: int
    status: str

    # observability
    trace: Annotated[list[dict[str, Any]], operator.add]
    errors: Annotated[list[str], operator.add]


def new_state(
    *,
    run_id: str,
    job_description: str,
    resume_text: str,
    max_revisions: int = 2,
) -> AgentState:
    return AgentState(
        run_id=run_id,
        job_description=job_description,
        resume_text=resume_text,
        jd_parsed=None,
        resume_parsed=None,
        match_result=None,
        optimized=None,
        review_feedback=None,
        final_output=None,
        next_node="",
        revision_count=0,
        max_revisions=max_revisions,
        status="running",
        trace=[],
        errors=[],
    )