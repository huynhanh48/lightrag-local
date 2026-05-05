"""OCRAdapter — pluggable OCR with engine fallback chain.

MVP: PaddleOCR (preferred), Tesseract (lightweight fallback), EasyOCR (test/
development convenience). Engines are lazily imported so the service can boot
without all three installed.

The adapter exposes a single async `image_to_text(bytes) -> str` interface.
Strategies (PDF/Image) depend on this seam, not on any specific OCR library.
"""
from __future__ import annotations

import asyncio
import io
import logging
from typing import Protocol

logger = logging.getLogger(__name__)


class OCREngine(Protocol):
    name: str

    async def recognize(self, image_bytes: bytes) -> str: ...


class OCRAdapter:
    """Try a chain of engines until one yields non-empty text."""

    def __init__(self, engines: list[OCREngine]) -> None:
        if not engines:
            raise ValueError("OCRAdapter requires at least one engine.")
        self._engines = engines

    async def image_to_text(self, image_bytes: bytes) -> str:
        last_error: Exception | None = None
        for engine in self._engines:
            try:
                text = await engine.recognize(image_bytes)
                if text.strip():
                    return text
            except Exception as exc:  # noqa: BLE001 - we want to try the next engine
                logger.warning("OCR engine %s failed: %s", engine.name, exc)
                last_error = exc
        if last_error is not None and len(self._engines) == 1:
            raise last_error
        return ""


# ---------- Engine implementations (lazy imports) ----------

class PaddleOCREngine:
    name = "paddleocr"

    def __init__(self, lang: str = "vi", use_gpu: bool = False) -> None:
        self._lang = lang
        self._use_gpu = use_gpu
        self._engine = None

    def _ensure_loaded(self) -> None:
        if self._engine is not None:
            return
        from paddleocr import PaddleOCR  # type: ignore[import-not-found]

        self._engine = PaddleOCR(use_angle_cls=True, lang=self._lang, use_gpu=self._use_gpu)

    async def recognize(self, image_bytes: bytes) -> str:
        return await asyncio.to_thread(self._recognize_sync, image_bytes)

    def _recognize_sync(self, image_bytes: bytes) -> str:
        self._ensure_loaded()
        import numpy as np
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        result = self._engine.ocr(np.array(image), cls=True)  # type: ignore[union-attr]
        if not result:
            return ""
        # PaddleOCR returns either [pages][lines] or [lines]; normalize.
        first = result[0] if result and isinstance(result[0], list) else result
        lines: list[str] = []
        for entry in first or []:
            if entry and len(entry) >= 2 and entry[1]:
                lines.append(str(entry[1][0]))
        return "\n".join(lines)


class TesseractEngine:
    name = "tesseract"

    def __init__(self, lang: str = "vie+eng") -> None:
        self._lang = lang

    async def recognize(self, image_bytes: bytes) -> str:
        return await asyncio.to_thread(self._recognize_sync, image_bytes)

    def _recognize_sync(self, image_bytes: bytes) -> str:
        import pytesseract  # type: ignore[import-not-found]
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        return pytesseract.image_to_string(image, lang=self._lang)


class EasyOCREngine:
    name = "easyocr"

    def __init__(self, languages: tuple[str, ...] = ("vi", "en"), use_gpu: bool = False) -> None:
        self._languages = list(languages)
        self._use_gpu = use_gpu
        self._reader = None

    def _ensure_loaded(self) -> None:
        if self._reader is not None:
            return
        import easyocr  # type: ignore[import-not-found]

        self._reader = easyocr.Reader(self._languages, gpu=self._use_gpu)

    async def recognize(self, image_bytes: bytes) -> str:
        return await asyncio.to_thread(self._recognize_sync, image_bytes)

    def _recognize_sync(self, image_bytes: bytes) -> str:
        self._ensure_loaded()
        import numpy as np
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        results = self._reader.readtext(np.array(image), detail=0)  # type: ignore[union-attr]
        return "\n".join(str(line) for line in results)


def build_default_ocr_adapter(
    *,
    primary: str = "paddleocr",
    languages_paddle: str = "vi",
    languages_tesseract: str = "vie+eng",
    languages_easyocr: tuple[str, ...] = ("vi", "en"),
    use_gpu: bool = False,
) -> OCRAdapter:
    """Wire the engine chain. Caller can rearrange `primary` for testing.

    The chain is tolerant: if PaddleOCR isn't installed, the adapter still
    works using Tesseract or EasyOCR — engines are only constructed lazily.
    """
    engine_map = {
        "paddleocr": PaddleOCREngine(lang=languages_paddle, use_gpu=use_gpu),
        "tesseract": TesseractEngine(lang=languages_tesseract),
        "easyocr": EasyOCREngine(languages=languages_easyocr, use_gpu=use_gpu),
    }
    if primary not in engine_map:
        raise ValueError(f"Unknown primary OCR engine: {primary!r}")
    ordered_keys = [primary] + [k for k in engine_map if k != primary]
    return OCRAdapter(engines=[engine_map[k] for k in ordered_keys])
