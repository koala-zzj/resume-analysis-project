"""Generate samples/sample_resume.pdf from the markdown sample.

    python scripts/make_sample_pdf.py
"""

from __future__ import annotations

import os
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]

FONT_CANDIDATES: list[tuple[str, int | None]] = [
    (r"C:\Windows\Fonts\msyh.ttc", 0),
    (r"C:\Windows\Fonts\simhei.ttf", None),
    (r"C:\Windows\Fonts\simsun.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
]


def register_font() -> str:
    for path, index in FONT_CANDIDATES:
        if not os.path.exists(path):
            continue
        try:
            kwargs = {"subfontIndex": index} if path.lower().endswith(".ttc") else {}
            pdfmetrics.registerFont(TTFont("SampleCJK", path, **kwargs))
            return "SampleCJK"
        except Exception:
            continue
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light"


def main() -> None:
    source = ROOT / "samples" / "sample_resume.md"
    target = ROOT / "samples" / "sample_resume.pdf"
    text = source.read_text(encoding="utf-8")

    font = register_font()
    pdf = canvas.Canvas(str(target), pagesize=A4)
    width, height = A4
    y = height - 55

    pdf.setFont(font, 10.5)
    for line in text.splitlines():
        if y < 55:
            pdf.showPage()
            pdf.setFont(font, 10.5)
            y = height - 55
        pdf.drawString(48, y, line)
        y -= 17

    pdf.save()
    print(f"wrote {target} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()