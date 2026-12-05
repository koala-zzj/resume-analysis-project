"""Safely put an API key into ``.env`` without shell history or screen echoes.

    .\\.venv\\Scripts\\python scripts\\set_key.py

The key is read with ``getpass`` (hidden), validated, and written as UTF-8.
Existing settings in ``.env`` are preserved; ``OFFLINE`` is forced to ``false``.
"""

from __future__ import annotations

import getpass
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
EXAMPLE_PATH = ROOT / ".env.example"


def _read_text(path: Path) -> str:
    """Decode UTF-8 or GBK so a Notepad-saved file does not break the update."""
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def main() -> int:
    print(f"目标文件：{ENV_PATH}")
    key = getpass.getpass("粘贴 DeepSeek API Key（输入不会显示）：").strip()
    key = key.strip().strip('"').strip("'")

    if not key.startswith("sk-") or len(key) < 20:
        print("格式不对：密钥应以 sk- 开头，长度至少 20 个字符。")
        return 1

    if ENV_PATH.exists():
        text = _read_text(ENV_PATH)
    elif EXAMPLE_PATH.exists():
        text = _read_text(EXAMPLE_PATH)
    else:
        text = ""

    lines = text.splitlines()
    replaced = False
    offline_set = False
    for index, line in enumerate(lines):
        if re.match(r"^\s*LLM_API_KEY\s*=", line):
            lines[index] = f"LLM_API_KEY={key}"
            replaced = True
        elif re.match(r"^\s*OFFLINE\s*=", line):
            lines[index] = "OFFLINE=false"
            offline_set = True

    if not replaced:
        lines.insert(0, f"LLM_API_KEY={key}")
    if not offline_set:
        lines.append("OFFLINE=false")

    ENV_PATH.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"已写入 {ENV_PATH}")
    print(f"密钥长度 {len(key)}，首尾未回显；OFFLINE=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())