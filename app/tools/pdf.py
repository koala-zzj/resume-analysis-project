"""PDF text extraction.

Kept out of the graph nodes: extracting bytes is an I/O concern, the resume
agent only sees text. That makes the node testable with a plain string and lets
the API return a clear 422 when a PDF is a scanned image.
"""

from __future__ import annotations

import io
import re
from pathlib import Path


class PDFExtractionError(RuntimeError):
    """Raised when a PDF cannot be turned into usable text."""


def normalize_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(lines).strip()


def extract_pdf_text(data: bytes, *, max_pages: int = 20) -> str:
    if not data or not data.startswith(b"%PDF"):
        raise PDFExtractionError("文件不是有效的 PDF（缺少 %PDF 文件头）")
    try:
        import pdfplumber
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise PDFExtractionError("缺少 pdfplumber 依赖，请先 pip install pdfplumber") from exc

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = pdf.pages[:max_pages]
            chunks = [page.extract_text() or "" for page in pages]
    except Exception as exc:  # noqa: BLE001 - pdfplumber raises many types
        raise PDFExtractionError(f"PDF 解析失败：{exc}") from exc

    text = normalize_text("\n\n".join(chunks))
    if len(text) < 30:
        raise PDFExtractionError(
            "PDF 未提取到有效文本，可能是扫描件；请上传文字版 PDF 或直接粘贴简历文本"
        )
    return text


def extract_pdf_text_from_path(path: str | Path, *, max_pages: int = 20) -> str:
    return extract_pdf_text(Path(path).read_bytes(), max_pages=max_pages)