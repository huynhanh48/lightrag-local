"""PDF strategy — hybrid extraction for Vietnamese mixed PDFs.

Per-page rules:
  1. Native text via PyMuPDF (cheap path, always tried first).
  2. If the native text looks like garbage (low printable-char ratio — broken
     CID encoding etc.) it is discarded and the page is treated as if it had
     no native text.
  3. If `ocr_embedded_images=True` (default) the page's embedded images are
     pulled out and OCR'd **in parallel** (bounded by `ocr_concurrency`).
     This catches text inside figures, stamps, scanned inserts inside an
     otherwise-native PDF — the common case for Vietnamese forms / official
     documents.
  4. If the page has no usable native text AND no embedded images yielded
     text, fall back to rendering the whole page and OCR'ing it (scanned
     PDFs).

The order matters: doing image-OCR before whole-page-render avoids double-OCR
for pages where the embedded images already contain the page's content.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Union

from RAGOrchestrator.Adapters.ocr_adapter import OCRAdapter
from RAGOrchestrator.Adapters.pdf_adapter import PDFAdapter
from RAGOrchestrator.InputProcessor import InputStrategy
from app.utils.text_quality import looks_like_garbage_text

logger = logging.getLogger(__name__)


class PDFStrategy(InputStrategy):
    def __init__(
        self,
        pdf_adapter: PDFAdapter,
        ocr_adapter: OCRAdapter,
        min_chars_per_page: int = 40,
        ocr_embedded_images: bool = True,
        ocr_concurrency: int = 4,
    ) -> None:
        self._pdf = pdf_adapter
        self._ocr = ocr_adapter
        self._min_chars_per_page = min_chars_per_page
        self._ocr_embedded_images = ocr_embedded_images
        # Bounds the number of concurrent OCR calls per *call* of extract_text.
        # Each PaddleOCR call holds a model in memory; >4 concurrent on CPU
        # tends to thrash without throughput gain.
        self._ocr_semaphore = asyncio.Semaphore(max(1, ocr_concurrency))

    async def extract_text(self, input_data: Union[bytes, str]) -> str:
        pdf_bytes = await _coerce_bytes(input_data)
        pages = await self._pdf.extract_pages(pdf_bytes)

        page_outputs: list[str] = []
        for page in pages:
            page_text = await self._extract_one_page(pdf_bytes, page.index, page.text)
            if page_text:
                page_outputs.append(page_text)
        return "\n\n".join(page_outputs)

    async def _extract_one_page(
        self, pdf_bytes: bytes, page_index: int, native_text: str
    ) -> str:
        native = (native_text or "").strip()
        # Treat broken-encoding text as if there was no text layer. This
        # commonly happens with PDFs whose font CMap is incomplete: PyMuPDF
        # returns text but the codepoints are private-use or replacement chars.
        if native and looks_like_garbage_text(native):
            logger.info(
                "page=%s: native text appears to be garbage (broken encoding); "
                "discarding and treating as scanned",
                page_index,
            )
            native = ""
        has_native_text = len(native) >= self._min_chars_per_page

        ocr_chunks: list[str] = []
        if self._ocr_embedded_images:
            ocr_chunks = await self._ocr_embedded_images_on_page(pdf_bytes, page_index)

        if has_native_text or ocr_chunks:
            parts = [native] if native else []
            parts.extend(ocr_chunks)
            return "\n".join(part for part in parts if part)

        # Page is image-only with no embedded image objects (typical scanned PDF):
        # render the entire page and OCR it.
        try:
            image_bytes = await self._pdf.render_page_image(pdf_bytes, page_index)
        except Exception as exc:  # noqa: BLE001
            logger.warning("render_page_image failed for page=%s: %s", page_index, exc)
            return ""
        ocr_text = (await self._ocr.image_to_text(image_bytes)).strip()
        return ocr_text

    async def _ocr_embedded_images_on_page(
        self, pdf_bytes: bytes, page_index: int
    ) -> list[str]:
        try:
            images = await self._pdf.extract_embedded_images(pdf_bytes, page_index)
        except Exception as exc:  # noqa: BLE001 - PDF may have malformed xref
            logger.warning(
                "extract_embedded_images failed for page=%s: %s", page_index, exc
            )
            return []
        if not images:
            return []

        async def _one(image) -> str:
            async with self._ocr_semaphore:
                try:
                    text = (await self._ocr.image_to_text(image.data)).strip()
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "OCR failed for embedded image page=%s xref=%s: %s",
                        page_index,
                        image.xref,
                        exc,
                    )
                    return ""
                return text

        # asyncio.gather preserves order, so the OCR'd output appears in the
        # same order the images do in the PDF — keeps reading order stable.
        results = await asyncio.gather(*(_one(img) for img in images))
        return [r for r in results if r]


async def _coerce_bytes(input_data: Union[bytes, str]) -> bytes:
    if isinstance(input_data, bytes):
        return input_data
    if isinstance(input_data, str):
        # Treat as filesystem path — caller controls validation/sandboxing.
        with open(input_data, "rb") as fh:
            return fh.read()
    raise TypeError(  # pragma: no cover - defensive
        f"PDFStrategy expected bytes or path str, got {type(input_data).__name__}"
    )
