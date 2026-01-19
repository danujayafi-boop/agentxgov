from __future__ import annotations

from dataclasses import dataclass
from typing import List

from pdfminer.high_level import extract_text
from pdfminer.pdfpage import PDFPage


@dataclass
class PdfExtraction:
    full_text: str
    pages: List[str]


def extract_pdf(content: bytes) -> PdfExtraction:
    pages: List[str] = []
    try:
        for page_number, _ in enumerate(PDFPage.get_pages(io_bytes(content)), start=1):
            page_text = extract_text(io_bytes(content), page_numbers=[page_number - 1])
            pages.append(page_text.strip())
    except Exception:
        pages = []
    if pages:
        full_text = "\n".join(pages)
    else:
        full_text = extract_text(io_bytes(content)) or ""
    return PdfExtraction(full_text=full_text, pages=pages)


def io_bytes(content: bytes):
    from io import BytesIO

    return BytesIO(content)
