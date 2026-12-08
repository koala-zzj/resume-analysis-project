"""Runtime configuration.

Everything is read from environment variables (optionally via a local ``.env``)
so the same code runs in the CLI, the API and tests. No third-party settings
library is required.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "runs.sqlite3"
DEFAULT_EXPORT_DIR = PROJECT_ROOT / "exports"


def _decode_env_bytes(data: bytes) -> str:
    """Accept UTF-8 (with or without BOM) and the GBK family Notepad may write."""
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def load_dotenv(path: Path | None = None) -> None:
    """Minimal ``.env`` loader: existing environment variables always win."""
    env_path = path or PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in _decode_env_bytes(env_path.read_bytes()).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name) or default)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(_env(name) or default)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    value = _env(name).lower()
    if not value:
        return default
    return value in {"1", "true", "yes", "on", "y"}


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str = "JobFit Agent"
    api_prefix: str = "/api/v1"

    # LLM (any OpenAI-compatible endpoint: DeepSeek, Qwen, Moonshot, vLLM ...)
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-chat"
    llm_temperature: float = 0.2
    llm_timeout_s: float = 120.0
    llm_max_repairs: int = 2

    # Workflow
    max_revisions: int = 2
    human_in_the_loop: bool = False
    offline: bool = False

    # Storage / export
    database_path: Path = DEFAULT_DB_PATH
    export_dir: Path = DEFAULT_EXPORT_DIR
    max_pdf_bytes: int = 10 * 1024 * 1024
    max_url_bytes: int = 3 * 1024 * 1024
    max_request_bytes: int = 15 * 1024 * 1024

    # Public deployment controls
    access_codes: tuple[str, ...] = ()
    daily_quota: int = 5
    demo_rate_limit: int = 0

    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        return cls(
            llm_api_key=_env("LLM_API_KEY") or _env("DEEPSEEK_API_KEY"),
            llm_base_url=_env("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/"),
            llm_model=_env("LLM_MODEL", "deepseek-chat"),
            llm_temperature=_env_float("LLM_TEMPERATURE", 0.2),
            llm_timeout_s=_env_float("LLM_TIMEOUT_S", 120.0),
            llm_max_repairs=_env_int("LLM_MAX_REPAIRS", 2),
            max_revisions=_env_int("MAX_REVISIONS", 2),
            human_in_the_loop=_env_bool("HUMAN_IN_THE_LOOP", False),
            offline=_env_bool("OFFLINE", False),
            database_path=Path(_env("DATABASE_PATH", str(DEFAULT_DB_PATH))),
            export_dir=Path(_env("EXPORT_DIR", str(DEFAULT_EXPORT_DIR))),
            max_pdf_bytes=_env_int("MAX_PDF_BYTES", 10 * 1024 * 1024),
            max_url_bytes=_env_int("MAX_URL_BYTES", 3 * 1024 * 1024),
            max_request_bytes=_env_int("MAX_REQUEST_BYTES", 15 * 1024 * 1024),
            access_codes=tuple(
                code.strip()
                for code in _env("ACCESS_CODES").split(",")
                if code.strip()
            ),
            daily_quota=_env_int("DAILY_QUOTA", 5),
            demo_rate_limit=_env_int("DEMO_RATE_LIMIT", 0),
            log_level=_env("LOG_LEVEL", "INFO").upper(),
        )

    @property
    def has_llm_credentials(self) -> bool:
        # Offline mode never calls a provider, so do not advertise a key that
        # the public demo does not use.
        return bool(self.llm_api_key) and not self.offline

    @property
    def require_access_code(self) -> bool:
        """Real deployments set ACCESS_CODES; the offline demo stays open."""
        return bool(self.access_codes)

    def ensure_dirs(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.export_dir.mkdir(parents=True, exist_ok=True)