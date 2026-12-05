"""Node registry used by the graph builder."""

from __future__ import annotations

from functools import partial
from typing import Any, Callable

from ..state import AgentState
from .common import GraphDeps, guarded
from .finalize import finalize
from .match import match
from .optimize import optimize
from .parse_jd import parse_jd
from .parse_resume import parse_resume
from .review import review


def build_nodes(deps: GraphDeps) -> dict[str, Callable[[AgentState], dict[str, Any]]]:
    return {
        "parse_jd": guarded("parse_jd", partial(parse_jd, deps=deps)),
        "parse_resume": guarded("parse_resume", partial(parse_resume, deps=deps)),
        "match": guarded("match", partial(match, deps=deps)),
        "optimize": guarded("optimize", partial(optimize, deps=deps)),
        "review": guarded("review", partial(review, deps=deps)),
        "finalize": guarded("finalize", partial(finalize, deps=deps)),
    }