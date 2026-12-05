"""Service layer: analysis, persistence, exports, human-in-the-loop."""

from __future__ import annotations

from dataclasses import replace

from app.demo import demo_script
from app.export.markdown import report_to_markdown
from app.llm import ScriptedLLM
from app.service import AnalyzeRequest, JobAssistantService
from app.storage import InMemoryRunStore


def test_analyze_persists_and_exports(service, sample_jd_text, sample_resume_text):
    result = service.analyze(
        AnalyzeRequest(jd_text=sample_jd_text, resume_text=sample_resume_text)
    )

    assert result.status == "completed"
    assert result.report is not None
    assert result.report.match_score == 74
    assert result.report.revision_count == 1
    assert "## 一、岗位匹配度" in result.markdown

    stored = service.get_run(result.run_id)
    assert stored is not None
    assert stored["status"] == "completed"
    assert stored["job_title"] == "高级后端工程师（Python 方向）"
    assert stored["score"] == 74

    assert service.list_runs()[0]["run_id"] == result.run_id

    markdown = service.export_markdown(result.run_id)
    assert markdown == result.markdown

    pdf = service.export_pdf(result.run_id)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_report_markdown_has_every_section(service, sample_jd_text, sample_resume_text):
    result = service.analyze(
        AnalyzeRequest(jd_text=sample_jd_text, resume_text=sample_resume_text)
    )
    markdown = report_to_markdown(result.report)
    for heading in ("岗位匹配度", "简历优化稿", "面试准备", "质检意见"):
        assert heading in markdown
    assert "480ms" in markdown


def test_human_in_the_loop_pauses_then_resumes(
    settings,
    scripted_llm,
    sample_jd_text,
    sample_resume_text,
):
    hitl_settings = replace(settings, human_in_the_loop=True)
    service = JobAssistantService(
        hitl_settings,
        llm=ScriptedLLM(demo_script()),
        store=InMemoryRunStore(),
    )
    try:
        preview = service.analyze(
            AnalyzeRequest(jd_text=sample_jd_text, resume_text=sample_resume_text)
        )
        assert preview.status == "awaiting_approval"
        assert preview.report is not None
        assert preview.report.status == "awaiting_approval"

        final = service.approve(preview.run_id)
        assert final.status == "completed"
        assert final.report is not None
        assert final.report.review.verdict == "pass"
    finally:
        service.close()


def test_missing_inputs_raise_clear_errors(service):
    import pytest

    with pytest.raises(ValueError, match="JD"):
        service.analyze(AnalyzeRequest(resume_text="Python 后端"))
    with pytest.raises(ValueError, match="简历"):
        service.analyze(AnalyzeRequest(jd_text="Python 后端"))