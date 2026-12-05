"""I/O tools used before the graph runs."""

from .pdf import PDFExtractionError, extract_pdf_text, extract_pdf_text_from_path, normalize_text
from .web import FetchError, fetch_page_text

__all__ = [
    "PDFExtractionError",
    "FetchError",
    "extract_pdf_text",
    "extract_pdf_text_from_path",
    "fetch_page_text",
    "normalize_text",
]