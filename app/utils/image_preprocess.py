"""Lightweight image preprocessing for OCR.

Runs immediately before any OCR engine sees the bytes. Goals:

  * **EXIF orientation fix** — camera / phone uploads store rotation as an
    EXIF tag and leave the pixel data untouched. PaddleOCR / Tesseract see
    the raw pixels, so a sideways photo OCRs as garbage. `exif_transpose`
    rewrites the pixels to match the displayed orientation.
  * **Grayscale** — most OCR engines internally convert to grayscale anyway;
    doing it here means smaller bytes hit the engine and the conversion is
    deterministic.
  * **Autocontrast** — stretches the histogram to full range, which helps a
    lot for low-light camera shots and lightly faded scans.

Deskew / denoise are deliberately *not* included here — they need OpenCV or
scipy and that's a much heavier dependency. Keep this file Pillow-only.

The function is bytes-in / bytes-out so callers can feed it transparently
into the existing `OCRAdapter.image_to_text(bytes)` seam.
"""

from __future__ import annotations

import io
import logging

from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

# Output format. PNG is lossless, accepted by PaddleOCR / Tesseract / EasyOCR.
_OUT_FORMAT = "PNG"


def preprocess_image_bytes(
    image_bytes: bytes,
    *,
    grayscale: bool = True,
    autocontrast: bool = True,
    fix_orientation: bool = True,
) -> bytes:
    """Return preprocessed image bytes (PNG). Falls back to the original
    bytes on any decoding error so a malformed image still reaches OCR
    (where the engine can produce a clearer error than a swallowed crash).
    """
    if not image_bytes:
        return image_bytes
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            if fix_orientation:
                img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            if grayscale:
                img = ImageOps.grayscale(img)
            if autocontrast:
                img = ImageOps.autocontrast(img)
            buf = io.BytesIO()
            img.save(buf, format=_OUT_FORMAT)
            return buf.getvalue()
    except Exception as exc:  # noqa: BLE001 - log and fall through to raw bytes
        logger.warning("preprocess_image_bytes failed, using original bytes: %s", exc)
        return image_bytes
