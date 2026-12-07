"""DOCX text extraction (Word resumes are common in the Chinese market)."""

from __future__ import annotations

import io

from docx import Document


class DocxExtractionError(Exception):
    """Raised when a .docx file cannot be opened or contains no text."""


def extract_docx_text(data: bytes) -> str:
    try:
        document = Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001 - third-party parser errors
        raise DocxExtractionError(f"Word 文件解析失败：{exc}") from exc

    parts: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                parts.append("\t".join(cells))

    text = "\n".join(parts).strip()
    if not text:
        raise DocxExtractionError("Word 文件中没有可读取的文字")
    return text