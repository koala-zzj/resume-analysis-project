"""Shared plumbing for graph nodes."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import wraps
from typing import Any, Callable

from ..llm import LLMClient
from ..state import AgentState

log = logging.getLogger(__name__)


@dataclass(slots=True)
class GraphDeps:
    """Everything a node needs that is not part of the state."""

    llm: LLMClient
    max_revisions: int = 2


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_event(
    node: str,
    status: str,
    started: float,
    detail: str = "",
) -> dict[str, Any]:
    return {
        "node": node,
        "status": status,
        "latency_ms": int((time.perf_counter() - started) * 1000),
        "detail": (detail or "")[:500],
        "at": utc_now(),
    }


def guarded(
    name: str,
    fn: Callable[[AgentState], dict[str, Any]],
) -> Callable[[AgentState], dict[str, Any]]:
    """Turn a node into a traced node that fails soft.

    A failure writes ``status=failed`` instead of raising, so the supervisor can
    route to ``finalize`` and the API can still return a partial, explainable
    result instead of a 500.
    """

    @wraps(fn)
    def wrapper(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            patch = fn(state) or {}
        except Exception as exc:  # noqa: BLE001 - deliberate boundary
            log.exception("node %s failed", name)
            return {
                "status": "failed",
                "errors": [f"{name}: {type(exc).__name__}: {exc}"],
                "trace": [make_event(name, "error", started, str(exc))],
            }

        summary = str(patch.pop("_summary", "") or "")
        existing = list(patch.get("trace") or [])
        patch["trace"] = [*existing, make_event(name, "ok", started, summary)]
        return patch

    return wrapper