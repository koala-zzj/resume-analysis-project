"""LangGraph wiring.

    START -> supervisor ─┬─> parse_jd ──────┐
                         ├─> parse_resume ──┤
                         ├─> match ─────────┤
                         ├─> optimize ──────┤
                         ├─> review ────────┤
                         └─> finalize -> END
              ^                                │
              └──────── every worker ──────────┘

The supervisor is a real graph node, not a Python ``if`` around the graph: it
owns the routing decision, writes it to state and is visible in the trace /
checkpoint history. That is what "supervisor pattern" should mean in practice.
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from .nodes import build_nodes
from .nodes.common import GraphDeps
from .nodes.supervisor import NODE_MAP, WORKERS, supervisor_node
from .state import AgentState

DEFAULT_RECURSION_LIMIT = 40


def build_graph(
    deps: GraphDeps,
    *,
    checkpointer: Any | None = None,
    human_in_the_loop: bool = False,
):
    """Compile the workflow.

    ``human_in_the_loop=True`` pauses right before ``finalize``; the caller
    resumes with ``graph.invoke(None, config)`` after a human approves.
    """
    builder = StateGraph(AgentState)
    for name, node in build_nodes(deps).items():
        builder.add_node(name, node)
    builder.add_node("supervisor", supervisor_node)

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        lambda state: state.get("next_node") or "finalize",
        NODE_MAP,
    )
    for worker in WORKERS:
        builder.add_edge(worker, "supervisor")
    builder.add_edge("finalize", END)

    return builder.compile(
        checkpointer=checkpointer,
        interrupt_before=["finalize"] if human_in_the_loop else None,
    )


def memory_checkpointer() -> MemorySaver:
    return MemorySaver()