"""User-facing labels must be Chinese; technical nouns stay untouched."""

from __future__ import annotations

import io

import pdfplumber

from app.export.markdown import report_to_markdown
from app.export.pdf import report_to_pdf_bytes
from app.labels import category_label, humanize, question_type_label, severity_label
from app.schemas import (
    FinalReport,
    InterviewQuestion,
    OptimizedResume,
    ReviewFeedback,
    ReviewIssue,
    StarOutline,
)


def _report() -> FinalReport:
    review = ReviewFeedback(
        verdict="pass",
        score=80,
        summary="存在 1 项 blocker，JD 要求 Kafka；bullet 2 未体现。",
        issues=[
            ReviewIssue(
                severity="blocker",
                category="missing_keyword",
                detail="JD 要求「Kafka」，bullet 2 未体现。",
                suggestion="补充真实的 Kafka 项目经历。",
            )
        ],
    )
    optimized = OptimizedResume(
        interview_questions=[
            InterviewQuestion(
                question="如何设计缓存？",
                category="technical",
                why_asked="JD 中的高并发场景",
                star=StarOutline(situation="读多写少", result="P95 480ms -> 120ms"),
            )
        ]
    )
    return FinalReport(
        run_id="run_labels",
        status="completed",
        review=review,
        optimized=optimized,
    )


def test_enum_labels_are_chinese():
    assert category_label("missing_keyword") == "关键词缺失"
    assert category_label("ats_format") == "筛选格式"
    assert severity_label("blocker") == "阻塞"
    assert question_type_label("technical") == "技术"
    assert question_type_label("岗位理解") == "岗位理解"


def test_humanize_keeps_technical_nouns():
    text = "JD 要求 FastAPI、Kafka 和 ATS 关键词，bullet 3 缺少量化。"
    result = humanize(text)
    assert "岗位要求" in result
    assert "简历筛选系统" in result
    assert "第3条" in result
    for noun in ("FastAPI", "Kafka"):
        assert noun in result


def test_humanize_translates_field_names():
    assert "个人简介" in humanize("summary 写“3 年经验”")
    assert "求职信" in humanize("cover_letter 写“过去三年”")
    assert "新增关键词" in humanize("keywords_added 列出“异步处理”")
    assert humanize("Microservices") == "微服务"


def test_markdown_has_no_english_enum_leftovers():
    markdown = report_to_markdown(_report())
    for chinese in ("关键词缺失", "阻塞", "岗位要求", "第2条", "回答提纲", "情境", "技术", "北京时间"):
        assert chinese in markdown
    for english in ("missing_keyword", "blocker", "STAR", "Bullet", "运行 ID"):
        assert english not in markdown


def test_pdf_has_no_english_enum_leftovers():
    data = report_to_pdf_bytes(_report())
    assert data.startswith(b"%PDF")
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    for chinese in ("关键词缺失", "阻塞", "岗位要求", "回答提纲"):
        assert chinese in text
    for english in ("missing_keyword", "blocker", "STAR"):
        assert english not in text