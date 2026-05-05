"""Image strategy — OCR a single image into text via OCRAdapter."""
from __future__ import annotations

from typing import Union

from RAGOrchestrator.Adapters.ocr_adapter import OCRAdapter
from RAGOrchestrator.InputProcessor import InputStrategy


class ImageStrategy(InputStrategy):
    def __init__(self, ocr_adapter: OCRAdapter) -> None:
        self._ocr = ocr_adapter

    async def extract_text(self, input_data: Union[bytes, str]) -> str:
        image_bytes = await _coerce_bytes(input_data)
        return (await self._ocr.image_to_text(image_bytes)).strip()


async def _coerce_bytes(input_data: Union[bytes, str]) -> bytes:
    if isinstance(input_data, bytes):
        return input_data
    if isinstance(input_data, str):
        with open(input_data, "rb") as fh:
            return fh.read()
    raise TypeError(  # pragma: no cover - defensive
        f"ImageStrategy expected bytes or path str, got {type(input_data).__name__}"
    )
