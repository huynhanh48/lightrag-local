"""PDFAdapter — PyMuPDF (fitz) wrapper. Native text extraction + page rendering
for OCR fallback. Synchronous PyMuPDF calls run in a thread pool so request
handlers stay non-blocking.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

import fitz  # PyMuPDF


@dataclass(frozen=True)
class PDFPage:
    index: int
    text: str


class PDFAdapter:
    def __init__(self, render_dpi: int = 200) -> None:
        # 200 DPI strikes a balance between OCR accuracy and CPU cost.
        self._render_dpi = render_dpi

    async def extract_pages(self, pdf_bytes: bytes) -> list[PDFPage]:
        return await asyncio.to_thread(self._extract_pages_sync, pdf_bytes)

    async def render_page_image(self, pdf_bytes: bytes, page_index: int) -> bytes:
        return await asyncio.to_thread(self._render_page_sync, pdf_bytes, page_index)

    def _extract_pages_sync(self, pdf_bytes: bytes) -> list[PDFPage]:
        pages: list[PDFPage] = []
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            for index, page in enumerate(doc):
                pages.append(PDFPage(index=index, text=page.get_text("text")))
        return pages

    def _render_page_sync(self, pdf_bytes: bytes, page_index: int) -> bytes:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            page = doc.load_page(page_index)
            pixmap = page.get_pixmap(dpi=self._render_dpi)
            return pixmap.tobytes("png")
