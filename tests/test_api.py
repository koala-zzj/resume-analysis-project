"""HTTP layer smoke tests against an injected offline service."""

from __future__ import annotations

import io

from docx import Document
from fastapi.testclient import TestClient

from app.main import create_app


def test_health_and_full_api_flow(service, sample_jd_text, sample_resume_text):
    app = create_app(service)
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        response = client.post(
            "/api/v1/analyze",
            data={"jd_text": sample_jd_text, "resume_text": sample_resume_text},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["status"] == "completed"
        assert body["report"]["match"]["match_score"] == 74

        run_id = body["run_id"]
        record = client.get(f"/api/v1/runs/{run_id}")
        assert record.status_code == 200
        assert record.json()["run_id"] == run_id

        listing = client.get("/api/v1/runs?limit=5")
        assert listing.status_code == 200
        assert listing.json()[0]["run_id"] == run_id

        markdown = client.get(f"/api/v1/runs/{run_id}/markdown")
        assert markdown.status_code == 200
        assert "岗位匹配度" in markdown.text

        pdf = client.get(f"/api/v1/runs/{run_id}/export?fmt=pdf")
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF")

        missing = client.get("/api/v1/runs/does-not-exist")
        assert missing.status_code == 404


def test_validation_errors(service, sample_jd_text):
    app = create_app(service)
    with TestClient(app) as client:
        no_resume = client.post("/api/v1/analyze", data={"jd_text": sample_jd_text})
        assert no_resume.status_code == 400

        no_jd = client.post("/api/v1/analyze", data={"resume_text": "Python 后端"})
        assert no_jd.status_code == 422


def test_console_page_is_chinese(service):
    app = create_app(service)
    with TestClient(app) as client:
        for path in ("/", "/docs"):
            response = client.get(path)
            assert response.status_code == 200
            assert "text/html" in response.headers["content-type"]
            assert "求职分析接口" in response.text
            assert "快速分析" in response.text
            assert "/api/v1/analyze" in response.text
            assert "Swagger" not in response.text


def test_docx_resume_is_accepted(service, sample_jd_text):
    document = Document()
    document.add_paragraph("张明")
    document.add_paragraph("技能：Python、FastAPI、PostgreSQL、Redis")
    buffer = io.BytesIO()
    document.save(buffer)

    app = create_app(service)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            data={"jd_text": sample_jd_text},
            files={
                "resume_file": (
                    "resume.docx",
                    buffer.getvalue(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed"


def test_image_resume_is_rejected(service, sample_jd_text):
    app = create_app(service)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            data={"jd_text": sample_jd_text},
            files={"resume_file": ("resume.png", b"\x89PNG\r\n\x1a\n" + b"0" * 120, "image/png")},
        )
    assert response.status_code == 400
    assert "图片" in response.json()["detail"]