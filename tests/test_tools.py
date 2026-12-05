"""Extraction tools: PDF text, HTML stripping, SSRF guard."""

from __future__ import annotations

import pytest

from app.tools.pdf import PDFExtractionError, extract_pdf_text
from app.tools.web import FetchError, ensure_public_url, html_to_text


def test_extract_text_from_generated_pdf(tmp_path):
    pytest.importorskip("reportlab")
    pytest.importorskip("pdfplumber")
    from reportlab.pdfgen import canvas

    path = tmp_path / "resume.pdf"
    pdf = canvas.Canvas(str(path))
    pdf.drawString(72, 720, "Python FastAPI PostgreSQL Redis Docker")
    pdf.showPage()
    pdf.save()

    text = extract_pdf_text(path.read_bytes())
    assert "Python" in text
    assert "FastAPI" in text


def test_reject_non_pdf_bytes():
    with pytest.raises(PDFExtractionError):
        extract_pdf_text(b"not a pdf")


def test_html_to_text_drops_scripts_and_keeps_blocks():
    html = """
    <html><head><title>JD</title><style>.x{color:red}</style></head>
    <body><h1>后端工程师</h1><p>要求 Python</p><script>alert(1)</script>
    <ul><li>FastAPI</li><li>Redis</li></ul></body></html>
    """
    text = html_to_text(html)
    assert "Python" in text
    assert "FastAPI" in text
    assert "alert" not in text
    assert "color:red" not in text


def test_ssrf_guard_blocks_private_hosts():
    for url in ("http://127.0.0.1/admin", "http://localhost:8000", "file:///etc/passwd"):
        with pytest.raises(FetchError):
            ensure_public_url(url)