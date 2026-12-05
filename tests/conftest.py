from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402
from app.demo import demo_script  # noqa: E402
from app.llm import ScriptedLLM  # noqa: E402
from app.service import JobAssistantService  # noqa: E402
from app.storage import InMemoryRunStore  # noqa: E402


@pytest.fixture
def sample_jd_text() -> str:
    return (ROOT / "samples" / "sample_jd.txt").read_text(encoding="utf-8")


@pytest.fixture
def sample_resume_text() -> str:
    return (ROOT / "samples" / "sample_resume.md").read_text(encoding="utf-8")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        offline=True,
        database_path=tmp_path / "runs.sqlite3",
        export_dir=tmp_path / "exports",
        max_revisions=2,
    )


@pytest.fixture
def scripted_llm() -> ScriptedLLM:
    return ScriptedLLM(demo_script())


@pytest.fixture
def service(settings: Settings, scripted_llm: ScriptedLLM):
    instance = JobAssistantService(
        settings,
        llm=scripted_llm,
        store=InMemoryRunStore(),
    )
    yield instance
    instance.close()