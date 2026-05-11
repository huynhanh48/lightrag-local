"""PDFAdapter — PyMuPDF (fitz) wrapper.

Capabilities exposed:
  * `extract_pages`             — native text per page (cheap path).
  * `render_page_image`         — full-page raster for whole-page OCR fallback
                                  (used when the page has no usable text layer).
  * `extract_embedded_images`   — pull every embedded image of one page out as
                                  raw bytes, so OCR can be run on each image
                                  in PDFs that mix native text with figures
                                  containing additional text (common in
                                  Vietnamese government / corporate forms).

Synchronous PyMuPDF calls run in a thread pool so request handlers stay
non-blocking.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PDFPage:
    index: int
    text: str


@dataclass(frozen=True)
class EmbeddedImage:
    page_index: int
    xref: int
    ext: str
    data: bytes


class PDFTooLargeError(ValueError):
    """Raised when a PDF's page count exceeds the configured cap."""


class PDFAdapter:
    def __init__(self, render_dpi: int = 200, max_pages: int | None = None) -> None:
        # 200 DPI strikes a balance between OCR accuracy and CPU cost.
        self._render_dpi = render_dpi
        # Hard cap on page count — protects OCR pipeline from a single huge PDF.
        self._max_pages = max_pages

    async def extract_pages(self, pdf_bytes: bytes) -> list[PDFPage]:
        return await asyncio.to_thread(self._extract_pages_sync, pdf_bytes)

    async def page_count(self, pdf_bytes: bytes) -> int:
        return await asyncio.to_thread(self._page_count_sync, pdf_bytes)

    def _page_count_sync(self, pdf_bytes: bytes) -> int:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            return doc.page_count

    async def render_page_image(self, pdf_bytes: bytes, page_index: int) -> bytes:
        return await asyncio.to_thread(self._render_page_sync, pdf_bytes, page_index)

    async def extract_embedded_images(
        self, pdf_bytes: bytes, page_index: int
    ) -> list[EmbeddedImage]:
        return await asyncio.to_thread(
            self._extract_embedded_images_sync, pdf_bytes, page_index
        )

    def _extract_pages_sync(self, pdf_bytes: bytes) -> list[PDFPage]:
        pages: list[PDFPage] = []
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            if self._max_pages is not None and doc.page_count > self._max_pages:
                raise PDFTooLargeError(
                    f"PDF has {doc.page_count} pages; limit is {self._max_pages}."
                )
            for index, page in enumerate(doc):
                pages.append(PDFPage(index=index, text=page.get_text("text")))
        return pages

    def _render_page_sync(self, pdf_bytes: bytes, page_index: int) -> bytes:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            page = doc.load_page(page_index)
            pixmap = page.get_pixmap(dpi=self._render_dpi)
            return pixmap.tobytes("png")

    def _extract_embedded_images_sync(
        self, pdf_bytes: bytes, page_index: int
    ) -> list[EmbeddedImage]:
        images: list[EmbeddedImage] = []
        seen_xrefs: set[int] = set()
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            page = doc.load_page(page_index)
            # full=True returns tuples that include the xref id; we use the xref
            # to deduplicate (the same image may appear on a page multiple times)
            # and to call doc.extract_image() for raw bytes.
            for info in page.get_images(full=True):
                xref = int(info[0])
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    img = doc.extract_image(xref)
                except Exception as exc:  # noqa: BLE001 - skip unreadable image
                    logger.warning(
                        "extract_image failed for xref=%s page=%s: %s",
                        xref,
                        page_index,
                        exc,
                    )
                    continue
                data = img.get("image")
                ext = str(img.get("ext", "png"))
                if not data:
                    continue
                images.append(
                    EmbeddedImage(
                        page_index=page_index,
                        xref=xref,
                        ext=ext,
                        data=bytes(data),
                    )
                )
        return images
