"""Diagnose which API key is effective and whether the account has balance.

    .\\.venv\\Scripts\\python scripts\\check_balance.py

Only masked fingerprints are printed; never the full key.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402

ENV_PATH = ROOT / ".env"


def _read_env_key() -> str:
    if not ENV_PATH.exists():
        return ""
    data = ENV_PATH.read_bytes()
    text = ""
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    match = re.search(r"^\s*LLM_API_KEY\s*=\s*(.*)$", text, re.MULTILINE)
    if not match:
        return ""
    return match.group(1).strip().strip('"').strip("'")


def _mask(key: str) -> str:
    if not key:
        return "<empty>"
    return f"{key[:3]}...{key[-4:]}  len={len(key)}"


def _balance(base_url: str, key: str) -> str:
    url = base_url.rstrip("/") + "/user/balance"
    try:
        response = httpx.get(
            url, headers={"Authorization": f"Bearer {key}"}, timeout=20
        )
    except httpx.HTTPError as exc:
        return f"请求失败: {type(exc).__name__}: {exc}"
    return f"HTTP {response.status_code}  {response.text[:300]}"


def main() -> int:
    settings = Settings.from_env()
    file_key = _read_env_key()
    env_key = os.environ.get("LLM_API_KEY", "")

    print(f".env 文件        : {ENV_PATH}")
    print(f".env 中的 key    : {_mask(file_key)}")
    print(f"进程环境变量 key : {_mask(env_key)}")
    print(f"实际生效的 key   : {_mask(settings.llm_api_key)}")
    print(f"实际生效的地址   : {settings.llm_base_url}")
    print(f"实际生效的模型   : {settings.llm_model}")
    print()

    checked: set[str] = set()
    for label, key in (
        ("实际生效", settings.llm_api_key),
        (".env 文件", file_key),
    ):
        if not key or key in checked:
            continue
        checked.add(key)
        print(f"[{label}] {_mask(key)}")
        print(f"  {_balance(settings.llm_base_url, key)}")

    if not checked:
        print("没有找到任何 LLM_API_KEY。")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())