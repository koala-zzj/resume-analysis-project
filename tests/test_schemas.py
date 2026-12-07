"""Schema invariants that protect the rest of the system."""

from __future__ import annotations

from app.schemas import FinalReport, MatchResult, ReviewFeedback, ScoreBreakdown


def test_match_score_is_derived_from_the_rubric():
    match = MatchResult.model_validate(
        {
            "match_score": 99,
            "score_breakdown": {
                "skill_coverage": 30,
                "experience_relevance": 21,
                "project_evidence": 15,
                "education_fit": 8,
            },
        }
    )
    assert match.match_score == 74


def test_breakdown_clamps_out_of_range_values():
    breakdown = ScoreBreakdown(
        skill_coverage=999,
        experience_relevance=-5,
        project_evidence=10,
        education_fit=10,
    )
    assert breakdown.normalized() == {
        "skill_coverage": 40,
        "experience_relevance": 0,
        "project_evidence": 10,
        "education_fit": 10,
    }
    assert breakdown.total == 60


def test_review_verdict_is_normalized():
    assert ReviewFeedback.model_validate({"verdict": "PASS"}).verdict == "pass"
    assert ReviewFeedback.model_validate({"verdict": "needs work"}).verdict == "revise"
    feedback = ReviewFeedback.model_validate(
        {
            "verdict": "pass",
            "score": 80,
            "issues": [{"severity": "HIGH", "detail": "x"}],
        }
    )
    assert feedback.issues[0].severity == "blocker"


def test_final_report_roundtrip():
    report = FinalReport(
        run_id="run_1",
        job_title="后端工程师",
        review=ReviewFeedback(verdict="pass", score=90),
    )
    assert FinalReport.model_validate(report.to_dict()).run_id == "run_1"
    assert report.match_score == 0


def test_match_result_dedupes_skills_across_lists():
    match = MatchResult.model_validate(
        {
            "matched_skills": ["Docker", "Python", "python", "微服务架构"],
            "partial_skills": ["Docker（仅容器化）", "微服务架构"],
            "missing_skills": ["Kafka", "Kafka"],
        }
    )

    # matched loses anything also present in partial/missing, and "python" is a dup
    assert match.matched_skills == ["Python"]
    assert match.partial_skills == ["Docker（仅容器化）", "微服务架构"]
    assert match.missing_skills == ["Kafka"]