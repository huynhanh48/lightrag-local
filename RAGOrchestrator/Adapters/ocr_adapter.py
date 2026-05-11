"""OCRAdapter — pluggable OCR with engine fallback chain.

Engines: PaddleOCR (preferred), Tesseract (lightweight fallback), EasyOCR
(test/dev convenience). Engines are lazily imported so the service can boot
without all three installed.

Behavior:
  * `image_to_text(bytes)` walks the engine chain until one returns a result
    that passes the quality guard (`min_chars`).
  * The result is a structured `OCRResult` carrying the recognized text and
    a per-engine mean confidence score (when the engine reports per-line
    confidence — currently PaddleOCR 3.x).
  * `engine_to_text(bytes)` (legacy) is preserved as `image_to_text` for
    backward compatibility — it returns just the string.

Quality guard:
  Engines that successfully run but return a tiny string (<min_chars) are
  treated as failed and the next engine is tried. This protects against
  cases where Paddle returns a single character from background noise.

Preload:
  `OCRAdapter.warmup()` calls `_ensure_loaded()` on every engine that
  supports it, so the first request after boot doesn't pay the model-download
  cost. Wired into the FastAPI lifespan when `OCR_PRELOAD=true`.
"""

from __future__ import annotations

import asyncio
import io
import logging
from dataclasses import dataclass
from typing import Protocol

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OCRResult:
    text: str
    engine: str
    # Mean recognition confidence in [0, 1] when the engine reports it; None
    # for engines that don't (Tesseract, EasyOCR with detail=0).
    mean_confidence: float | None


class OCREngine(Protocol):
    name: str

    async def recognize(self, image_bytes: bytes) -> OCRResult: ...

    def warmup(self) -> None: ...


class OCRLowQualityError(RuntimeError):
    """Raised when every engine in the chain produced a too-short result.

    Distinguishes "OCR ran but found nothing meaningful" from "OCR engine
    crashed". Routers / pipelines map this to a 422.
    """


class OCRAdapter:
    """Try a chain of engines until one yields text that passes the guard."""

    def __init__(
        self,
        engines: list[OCREngine],
        *,
        min_chars: int = 1,
        raise_on_low_quality: bool = False,
    ) -> None:
        if not engines:
            raise ValueError("OCRAdapter requires at least one engine.")
        self._engines = engines
        self._min_chars = min_chars
        self._raise_on_low_quality = raise_on_low_quality

    async def image_to_text(self, image_bytes: bytes) -> str:
        """Backward-compatible entry point — returns the recognized string."""
        result = await self.image_to_result(image_bytes)
        return result.text

    async def image_to_result(self, image_bytes: bytes) -> OCRResult:
        last_error: Exception | None = None
        best_attempt: OCRResult | None = None
        for engine in self._engines:
            try:
                result = await engine.recognize(image_bytes)
            except Exception as exc:  # noqa: BLE001 - we want to try the next engine
                logger.warning("OCR engine %s failed: %s", engine.name, exc)
                last_error = exc
                continue
            if len(result.text.strip()) >= self._min_chars:
                return result
            # Track the longest "weak" result so the caller still sees something.
            if best_attempt is None or len(result.text) > len(best_attempt.text):
                best_attempt = result

        if best_attempt is not None and not self._raise_on_low_quality:
            return best_attempt
        if best_attempt is not None and self._raise_on_low_quality:
            raise OCRLowQualityError(
                f"All engines ran but produced <{self._min_chars} chars."
            )
        if last_error is not None:
            # Every engine crashed.
            if len(self._engines) == 1:
                raise last_error
            raise OCRLowQualityError(
                "All OCR engines failed to produce any output."
            ) from last_error
        return OCRResult(text="", engine="none", mean_confidence=None)

    def warmup(self) -> None:
        for engine in self._engines:
            try:
                engine.warmup()
            except Exception as exc:  # noqa: BLE001 - warmup is best-effort
                logger.warning("OCR engine %s warmup failed: %s", engine.name, exc)


# ---------- Engine implementations (lazy imports) ----------


class PaddleOCREngine:
    """PaddleOCR 3.x adapter.

    The 3.x API is significantly different from 2.x:
      * `use_angle_cls` was renamed to `use_textline_orientation`.
      * `use_gpu` is gone — device is picked from the installed paddle wheel
        (`paddlepaddle` vs `paddlepaddle-gpu`).
      * `.ocr(img, cls=True)` is deprecated; the new entry point is
        `.predict(input=img)` which returns a list of dict-like results
        carrying `rec_texts` (list[str]) and `rec_scores` (list[float]).
    """

    name = "paddleocr"

    def __init__(self, lang: str = "vi", use_textline_orientation: bool = True) -> None:
        self._lang = lang
        self._use_textline_orientation = use_textline_orientation
        self._engine = None

    def warmup(self) -> None:
        self._ensure_loaded()

    def _ensure_loaded(self) -> None:
        if self._engine is not None:
            return
        from paddleocr import PaddleOCR  # type: ignore[import-not-found]

        # Paddle 3.x signature. We pass only what the new API understands —
        # callers used to set use_gpu via env but Paddle now picks the device
        # from the installed wheel.
        self._engine = PaddleOCR(
            use_textline_orientation=self._use_textline_orientation,
            lang=self._lang,
        )

    async def recognize(self, image_bytes: bytes) -> OCRResult:
        return await asyncio.to_thread(self._recognize_sync, image_bytes)

    def _recognize_sync(self, image_bytes: bytes) -> OCRResult:
        self._ensure_loaded()
        import numpy as np
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        arr = np.array(image)
        # 3.x: predict returns a list of result objects per input image.
        results = self._engine.predict(input=arr)  # type: ignore[union-attr]
        if not results:
            return OCRResult(text="", engine=self.name, mean_confidence=None)
        first = results[0]
        # Result objects expose dict-like access for rec_texts / rec_scores.
        texts = list(first.get("rec_texts") or [])
        scores = list(first.get("rec_scores") or [])
        text = "\n".join(str(t) for t in texts if t)
        mean_conf: float | None = None
        if scores:
            try:
                mean_conf = float(sum(float(s) for s in scores) / len(scores))
            except (TypeError, ValueError):
                mean_conf = None
        return OCRResult(text=text, engine=self.name, mean_confidence=mean_conf)


class TesseractEngine:
    name = "tesseract"

    def __init__(self, lang: str = "vie+eng") -> None:
        self._lang = lang

    def warmup(self) -> None:
        # Tesseract is a system binary — nothing to preload from Python.
        pass

    async def recognize(self, image_bytes: bytes) -> OCRResult:
        return await asyncio.to_thread(self._recognize_sync, image_bytes)

    def _recognize_sync(self, image_bytes: bytes) -> OCRResult:
        import pytesseract  # type: ignore[import-not-found]
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        text = pytesseract.image_to_string(image, lang=self._lang)
        return OCRResult(text=text, engine=self.name, mean_confidence=None)


class EasyOCREngine:
    name = "easyocr"

    def __init__(
        self,
        languages: tuple[str, ...] = ("vi", "en"),
        use_gpu: bool = False,
    ) -> None:
        self._languages = list(languages)
        self._use_gpu = use_gpu
        self._reader = None

    def warmup(self) -> None:
        self._ensure_loaded()

    def _ensure_loaded(self) -> None:
        if self._reader is not None:
            return
        import easyocr  # type: ignore[import-not-found]

        self._reader = easyocr.Reader(self._languages, gpu=self._use_gpu)

    async def recognize(self, image_bytes: bytes) -> OCRResult:
        return await asyncio.to_thread(self._recognize_sync, image_bytes)

    def _recognize_sync(self, image_bytes: bytes) -> OCRResult:
        self._ensure_loaded()
        import numpy as np
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        results = self._reader.readtext(np.array(image), detail=0)  # type: ignore[union-attr]
        text = "\n".join(str(line) for line in results)
        return OCRResult(text=text, engine=self.name, mean_confidence=None)


def _engine_is_available(name: str) -> bool:
    """Probe whether an engine's runtime deps are importable.

    Cheap import-only check; runs once at boot so unavailable engines are
    dropped from the chain instead of failing once per page during OCR.
    """
    import importlib.util
    import shutil

    if name == "paddleocr":
        return (
            importlib.util.find_spec("paddleocr") is not None
            and importlib.util.find_spec("paddle") is not None
        )
    if name == "tesseract":
        return (
            importlib.util.find_spec("pytesseract") is not None
            and shutil.which("tesseract") is not None
        )
    if name == "easyocr":
        return importlib.util.find_spec("easyocr") is not None
    return False


def build_default_ocr_adapter(
    *,
    primary: str = "paddleocr",
    languages_paddle: str = "vi",
    languages_tesseract: str = "vie+eng",
    languages_easyocr: tuple[str, ...] = ("vi", "en"),
    use_gpu: bool = False,
    min_chars: int = 1,
) -> OCRAdapter:
    """Wire the engine chain. Caller can rearrange `primary` for testing.

    Engines whose Python/system deps are missing are dropped from the chain
    at construction time so they don't log a warning on every page.

    `use_gpu` only affects EasyOCR — Paddle 3.x picks the device from the
    installed paddle wheel and Tesseract is a system binary.
    """
    engine_map: dict[str, OCREngine] = {
        "paddleocr": PaddleOCREngine(lang=languages_paddle),
        "tesseract": TesseractEngine(lang=languages_tesseract),
        "easyocr": EasyOCREngine(languages=languages_easyocr, use_gpu=use_gpu),
    }
    if primary not in engine_map:
        raise ValueError(f"Unknown primary OCR engine: {primary!r}")
    ordered_keys = [primary] + [k for k in engine_map if k != primary]
    available = [k for k in ordered_keys if _engine_is_available(k)]
    if not available:
        raise RuntimeError(
            "No OCR engine available. Install one of paddleocr / pytesseract "
            "(+ tesseract binary) / easyocr."
        )
    skipped = [k for k in ordered_keys if k not in available]
    if skipped:
        logger.info("OCR chain: skipping unavailable engines: %s", ", ".join(skipped))
    logger.info("OCR chain: %s", " -> ".join(available))
    return OCRAdapter(
        engines=[engine_map[k] for k in available],
        min_chars=min_chars,
    )
