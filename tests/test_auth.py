"""Invite-code access and per-code daily quota."""

from __future__ import annotations

from dataclasses import replace

from fastapi.testclient import TestClient

from app.demo import demo_script
from app.llm import ScriptedLLM
from app.main import create_app
from app.service import JobAssistantService
from app.storage import InMemoryRunStore


def _service(settings, codes=("code-a", "code-b"), quota=2):
    return JobAssistantService(
        replace(settings, access_codes=codes, daily_quota=quota),
        llm=ScriptedLLM(demo_script()),
        store=InMemoryRunStore(),
    )


def test_access_code_required_and_quota(settings, sample_jd_text, sample_resume_text):
    service = _service(settings)
    app = create_app(service)
    payload = {"jd_text": sample_jd_text, "resume_text": sample_resume_text}

    with TestClient(app) as client:
        status = client.get("/api/v1/auth/status").json()
        assert status["auth_required"] is True
        assert status["valid"] is False

        verified = client.post("/api/v1/auth/verify", json={"code": "code-a"})
        assert verified.status_code == 200
        assert verified.json()["valid"] is True

        assert client.post("/api/v1/analyze", data=payload).status_code == 401

        wrong = client.post(
            "/api/v1/analyze", data=payload, headers={"X-Access-Code": "nope"}
        )
        assert wrong.status_code == 403

        headers = {"X-Access-Code": "code-a"}
        first = client.post("/api/v1/analyze", data=payload, headers=headers)
        assert first.status_code == 200, first.text
        assert first.json()["status"] == "completed"

        state = client.get("/api/v1/auth/status", headers=headers).json()
        assert state["valid"] is True
        assert state["remaining"] == 1

        second = client.post("/api/v1/analyze", data=payload, headers=headers)
        assert second.status_code == 200

        blocked = client.post("/api/v1/analyze", data=payload, headers=headers)
        assert blocked.status_code == 429
        assert "额度" in blocked.json()["detail"]


def test_public_demo_rate_limit(settings, sample_jd_text, sample_resume_text):
    service = JobAssistantService(
        replace(settings, access_codes=(), demo_rate_limit=1),
        llm=ScriptedLLM(demo_script()),
        store=InMemoryRunStore(),
    )
    app = create_app(service)
    payload = {"jd_text": sample_jd_text, "resume_text": sample_resume_text}

    with TestClient(app) as client:
        first = client.post("/api/v1/analyze", data=payload)
        assert first.status_code == 200
        second = client.post("/api/v1/analyze", data=payload)
        assert second.status_code == 429
        assert "演示" in second.json()["detail"]


def test_runs_are_isolated_by_access_code(settings, sample_jd_text, sample_resume_text):
    service = _service(settings)
    app = create_app(service)
    payload = {"jd_text": sample_jd_text, "resume_text": sample_resume_text}
    a_headers = {"X-Access-Code": "code-a"}
    b_headers = {"X-Access-Code": "code-b"}

    with TestClient(app) as client:
        created = client.post("/api/v1/analyze", data=payload, headers=a_headers)
        assert created.status_code == 200
        run_id = created.json()["run_id"]

        assert client.get("/api/v1/runs", headers=a_headers).json()[0]["run_id"] == run_id
        assert client.get("/api/v1/runs", headers=b_headers).json() == []
        assert client.get(f"/api/v1/runs/{run_id}", headers=b_headers).status_code == 404
        assert client.get(f"/api/v1/runs/{run_id}", headers=a_headers).status_code == 200

        export_b = client.get(f"/api/v1/runs/{run_id}/export?fmt=pdf", headers=b_headers)
        assert export_b.status_code == 404
        export_a = client.get(f"/api/v1/runs/{run_id}/export?fmt=pdf", headers=a_headers)
        assert export_a.status_code == 200
        assert export_a.content.startswith(b"%PDF")