"""Shared pytest fixtures for the input-pipeline tests.

We deliberately avoid spinning up real OCR engines (PaddleOCR/Tesseract pull
heavy native dependencies and add seconds per test). Instead, tests inject a
`StubOCRAdapter` that returns scripted answers so we can assert pipeline
*orchestration* — what gets sent to OCR, when whole-page fallback fires,
how text and OCR output are merged — without depending on the real engines.
"""
from __future__ import annotations

from typing import Callable

import pytest


from RAGOrchestrator.Adapters.ocr_adapter import OCRResult


class StubOCRAdapter:
    """Quacks like RAGOrchestrator.Adapters.ocr_adapter.OCRAdapter."""

    def __init__(self, responder: Callable[[bytes], str] | None = None) -> None:
        self._responder = responder or (lambda _b: "")
        self.calls: list[bytes] = []

    async def image_to_text(self, image_bytes: bytes) -> str:
        self.calls.append(image_bytes)
        return self._responder(image_bytes)

    async def image_to_result(self, image_bytes: bytes) -> OCRResult:
        text = await self.image_to_text(image_bytes)
        return OCRResult(text=text, engine="stub", mean_confidence=None)


@pytest.fixture
def make_stub_ocr() -> Callable[..., StubOCRAdapter]:
    def _factory(responder: Callable[[bytes], str] | None = None) -> StubOCRAdapter:
        return StubOCRAdapter(responder=responder)

    return _factory
