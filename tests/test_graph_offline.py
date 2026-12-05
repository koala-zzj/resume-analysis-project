"""End-to-end graph execution with a deterministic LLM."""

from __future__ import annotations

from app.demo import demo_script
from app.graph import build_graph, memory_checkpointer
from app.llm import ScriptedLLM
from app.nodes.common import GraphDeps
from app.state import new_state


def _run(script: dict, resume_text: str, *, tag: str = "test", max_revisions: int = 2):
    graph = build_graph(
        GraphDeps(llm=ScriptedLLM(script), max_revisions=max_revisions),
        checkpointer=memory_checkpointer(),
    )
    state = new_state(
        run_id=tag,
        job_description="高级后端工程师，要求 Python、FastAPI、Redis、Kafka、Kubernetes。",
        resume_text=resume_text,
        max_revisions=max_revisions,
    )
    return graph.invoke(
        state,
        {"configurable": {"thread_id": tag}, "recursion_limit": 40},
    )


def _nodes(result: dict) -> list[str]:
    return [event["node"] for event in result["trace"] if event["node"] != "supervisor"]


def test_offline_run_revises_once_then_completes(sample_resume_text: str):
    result = _run(demo_script(), sample_resume_text)

    assert result["status"] == "completed"
    assert result["revision_count"] == 1
    assert _nodes(result) == [
        "parse_jd",
        "parse_resume",
        "match",
        "optimize",
        "review",
        "optimize",
        "review",
        "finalize",
    ]

    report = result["final_output"]
    assert report["status"] == "completed"
    assert report["match"]["match_score"] == 74
    assert report["review"]["verdict"] == "pass"

    optimized_text = " ".join(
        bullet["optimized"] for bullet in report["optimized"]["optimized_bullets"]
    )
    assert "Redis" in optimized_text
    assert "300%" not in optimized_text


def test_revision_budget_forces_delivery(sample_resume_text: str):
    script = demo_script()
    script["ReviewFeedback"] = {
        "verdict": "revise",
        "score": 40,
        "issues": [
            {
                "severity": "blocker",
                "category": "other",
                "detail": "始终不通过",
                "suggestion": "继续修改",
            }
        ],
        "summary": "模拟审核不通过",
    }

    result = _run(script, sample_resume_text, tag="cap", max_revisions=2)

    assert result["status"] == "needs_attention"
    assert result["revision_count"] == 2
    assert result["final_output"]["review"]["verdict"] == "revise"
    assert _nodes(result).count("optimize") == 3


def test_node_failure_still_produces_a_report(sample_resume_text: str):
    script = demo_script()
    script.pop("ResumeProfile")

    result = _run(script, sample_resume_text, tag="broken")

    assert result["status"] == "failed"
    assert result["final_output"]["status"] == "failed"
    assert any("parse_resume" in error for error in result["errors"])