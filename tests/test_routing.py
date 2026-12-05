"""Supervisor routing is a pure function, so it is tested without a graph."""

from __future__ import annotations

from app.nodes.supervisor import decide_next


def _state(**overrides):
    base = {
        "status": "running",
        "jd_parsed": {"job_title": "x"},
        "resume_parsed": {"skills": ["Python"]},
        "match_result": {"match_score": 70},
        "optimized": {"optimized_bullets": []},
        "review_feedback": None,
        "revision_count": 0,
        "max_revisions": 2,
    }
    base.update(overrides)
    return base


def test_runs_workers_in_dependency_order():
    assert decide_next({}) == "parse_jd"
    assert decide_next(_state(jd_parsed=None)) == "parse_jd"
    assert decide_next(_state(resume_parsed=None)) == "parse_resume"
    assert decide_next(_state(match_result=None)) == "match"
    assert decide_next(_state(optimized=None)) == "optimize"
    assert decide_next(_state(review_feedback=None)) == "review"


def test_pass_goes_to_finalize():
    state = _state(review_feedback={"verdict": "pass", "issues": []})
    assert decide_next(state) == "finalize"


def test_revise_loops_until_budget_is_spent():
    revise = {"verdict": "revise", "issues": []}
    assert decide_next(_state(review_feedback=revise, revision_count=0)) == "optimize"
    assert decide_next(_state(review_feedback=revise, revision_count=1)) == "optimize"
    assert decide_next(_state(review_feedback=revise, revision_count=2)) == "finalize"


def test_failed_graph_finishes_instead_of_hanging():
    assert decide_next(_state(status="failed")) == "finalize"