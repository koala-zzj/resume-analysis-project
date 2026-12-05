"""Rule engine: the part of the reviewer that must never be stochastic."""

from __future__ import annotations

from app.review.rules import run_rule_checks
from app.schemas import (
    BulletRewrite,
    JDProfile,
    OptimizedResume,
    ResumeProfile,
)


def _jd(**overrides) -> JDProfile:
    data = {
        "job_title": "后端工程师",
        "required_skills": ["Python", "Redis"],
        "keywords": ["Python", "Redis"],
    }
    data.update(overrides)
    return JDProfile.model_validate(data)


def _resume(**overrides) -> ResumeProfile:
    data = {
        "skills": ["Python", "Redis"],
        "experiences": [
            {
                "company": "A",
                "responsibilities": ["使用 Redis 做缓存"],
                "achievements": ["P95 从 480ms 降至 120ms"],
            }
        ],
    }
    data.update(overrides)
    return ResumeProfile.model_validate(data)


def _optimized(*bullets: str, summary: str = "Python 后端工程师") -> OptimizedResume:
    return OptimizedResume.model_validate(
        {
            "summary": summary,
            "optimized_bullets": [
                {"source": "", "optimized": bullet, "rationale": "", "keywords_used": []}
                for bullet in bullets
            ],
        }
    )


def _categories(issues, severity=None):
    return [
        issue.category
        for issue in issues
        if severity is None or issue.severity == severity
    ]


def test_dropping_a_supported_keyword_is_a_blocker():
    optimized = _optimized(
        "主导订单服务重构，支撑日均 200 万次调用。",
        "优化接口性能，P95 从 480ms 降至 120ms。",
        "交付 3 个微服务，发布效率提升 40%。",
    )
    issues = run_rule_checks(_jd(), _resume(), optimized, "使用 Redis 做缓存，P95 从 480ms 降至 120ms")
    assert "missing_keyword" in _categories(issues, "blocker")


def test_fabricated_number_is_a_blocker():
    optimized = _optimized(
        "主导订单服务重构，接口 QPS 提升 300%。",
        "优化缓存，P95 从 480ms 降至 120ms。",
        "交付 3 个微服务。",
    )
    issues = run_rule_checks(_jd(), _resume(), optimized, "P95 从 480ms 降至 120ms")
    blockers = [issue for issue in issues if issue.severity == "blocker"]
    assert any(issue.category == "fabrication" and "300" in issue.detail for issue in blockers)


def test_skill_absent_from_resume_is_only_a_gap_warning():
    jd = _jd(required_skills=["Kafka"], keywords=["Kafka"])
    issues = run_rule_checks(jd, _resume(), _optimized("主导订单服务重构。"), "使用 Redis 做缓存")
    kafka_issues = [issue for issue in issues if "Kafka" in issue.detail]
    assert kafka_issues
    assert all(issue.severity == "warning" for issue in kafka_issues)


def test_clean_draft_has_no_blockers():
    optimized = _optimized(
        "主导订单服务重构，基于 Redis 缓存支撑日均 200 万次调用。",
        "优化商品详情接口，P95 从 480ms 降至 120ms。",
        "交付 3 个微服务，发布效率提升 40%。",
        summary="Python 后端工程师，熟悉 Redis。",
    )
    resume_text = "使用 Redis 做缓存；P95 从 480ms 降至 120ms；日均 200 万次调用；3 个微服务；提升 40%"
    issues = run_rule_checks(_jd(), _resume(), optimized, resume_text)
    assert not [issue for issue in issues if issue.severity == "blocker"]