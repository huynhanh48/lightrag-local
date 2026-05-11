"""Tests for app.utils.image_preprocess.

Pillow-only preprocessing — these tests don't need any OCR engine. The
function should:
  * always return PNG bytes for valid images
  * convert to grayscale by default
  * not crash on empty/garbage input (caller still needs working bytes;
    we return the original to let OCR produce a clearer error)
"""
from __future__ import annotations

import io

import pytest
from PIL import Image

from app.utils.image_preprocess import preprocess_image_bytes


def _make_png(color: tuple[int, int, int] = (200, 50, 50)) -> bytes:
    img = Image.new("RGB", (40, 30), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.unit
def test_returns_png_grayscale_by_default() -> None:
    out = preprocess_image_bytes(_make_png())
    img = Image.open(io.BytesIO(out))
    assert img.format == "PNG"
    assert img.mode == "L"


@pytest.mark.unit
def test_keeps_color_when_grayscale_disabled() -> None:
    out = preprocess_image_bytes(_make_png(), grayscale=False)
    img = Image.open(io.BytesIO(out))
    assert img.mode in ("RGB", "L")  # depends on source
    assert img.mode == "RGB"


@pytest.mark.unit
def test_empty_bytes_pass_through() -> None:
    assert preprocess_image_bytes(b"") == b""


@pytest.mark.unit
def test_garbage_bytes_pass_through_for_engine_error_clarity() -> None:
    raw = b"not an image"
    # Falls back to the raw input rather than masking the failure.
    assert preprocess_image_bytes(raw) == raw


@pytest.mark.unit
def test_autocontrast_does_not_crash_on_uniform_image() -> None:
    # All-black image — autocontrast on a flat histogram is a known edge case.
    img = Image.new("L", (20, 20), color=0)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    out = preprocess_image_bytes(buf.getvalue())
    Image.open(io.BytesIO(out)).verify()
