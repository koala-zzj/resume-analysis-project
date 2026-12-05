"""Exercise the real HTTP client against a local stub server (no API key)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.llm import LLMError, OpenAICompatibleLLM, extract_json_object
from app.schemas import JDProfile


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        length = int(self.headers.get("content-length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        self.server.requests.append(payload)  # type: ignore[attr-defined]

        content = self.server.responses.pop(0)  # type: ignore[attr-defined]
        body = json.dumps(
            {
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7},
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:  # silence the test server
        return None


@pytest.fixture
def stub_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.responses = []  # type: ignore[attr-defined]
    server.requests = []  # type: ignore[attr-defined]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def _client(server, *, max_repairs: int = 2) -> OpenAICompatibleLLM:
    return OpenAICompatibleLLM(
        api_key="test-key",
        base_url=f"http://127.0.0.1:{server.server_port}/v1",
        model="test-model",
        max_repairs=max_repairs,
    )


def test_structured_output_accepts_fenced_json(stub_server):
    stub_server.responses.append(
        '```json\n{"job_title": "后端工程师", "required_skills": ["Python"]}\n```'
    )
    client = _client(stub_server)
    try:
        profile = client.structured(schema=JDProfile, system="system", user="jd")
    finally:
        client.close()

    assert profile.job_title == "后端工程师"
    assert profile.required_skills == ["Python"]
    assert client.usage.calls == 1


def test_invalid_payload_is_repaired_then_validated(stub_server):
    stub_server.responses.extend(
        [
            '{"required_skills": ["Python"]}',  # missing job_title -> validation error
            '{"job_title": "数据工程师", "required_skills": ["SQL"]}',
        ]
    )
    client = _client(stub_server)
    try:
        profile = client.structured(schema=JDProfile, system="system", user="jd")
    finally:
        client.close()

    assert profile.job_title == "数据工程师"
    assert client.usage.calls == 2
    # the repair turn must send the validation error back to the model
    repair_messages = stub_server.requests[1]["messages"]
    assert any("未通过校验" in message.get("content", "") for message in repair_messages)


def test_exhausted_repairs_raise_llm_error(stub_server):
    stub_server.responses.extend(["not json", "still not json"])
    client = _client(stub_server, max_repairs=1)
    try:
        with pytest.raises(LLMError):
            client.structured(schema=JDProfile, system="system", user="jd")
    finally:
        client.close()


def test_extract_json_object_ignores_surrounding_text():
    raw = '思考过程...\n{"a": {"b": 1}}\n结束'
    assert extract_json_object(raw) == '{"a": {"b": 1}}'