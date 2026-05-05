"""PDF strategy — PyMuPDF first, fall back to OCR for scanned PDFs."""
from __future__ import annotations

from typing import Union

from RAGOrchestrator.Adapters.pdf_adapter import PDFAdapter
from RAGOrchestrator.Adapters.ocr_adapter import OCRAdapter
from RAGOrchestrator.InputProcessor import InputStrategy


class PDFStrategy(InputStrategy):
    """Extract text from a PDF.

    Behavior:
      1. PyMuPDF extracts native text.
      2. If a page yields too little text (likely scanned), the page is rendered
         to an image and OCR'd via OCRAdapter.

    This avoids running OCR on text-native PDFs (cheap path) and keeps the API
    correct for mixed/scanned documents.
    """

    def __init__(
        self,
        pdf_adapter: PDFAdapter,
        ocr_adapter: OCRAdapter,
        min_chars_per_page: int = 40,
    ) -> None:
        self._pdf = pdf_adapter
        self._ocr = ocr_adapter
        self._min_chars_per_page = min_chars_per_page

    async def extract_text(self, input_data: Union[bytes, str]) -> str:
        pdf_bytes = await _coerce_bytes(input_data)

        pages = await self._pdf.extract_pages(pdf_bytes)
        outputs: list[str] = []
        for index, page in enumerate(pages):
            text = (page.text or "").strip()
            if len(text) < self._min_chars_per_page:
                # Likely scanned — render page and OCR it.
                image_bytes = await self._pdf.render_page_image(pdf_bytes, index)
                text = (await self._ocr.image_to_text(image_bytes)).strip()
            if text:
                outputs.append(text)
        return "\n\n".join(outputs)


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
