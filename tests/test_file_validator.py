"""Tests for app.utils.file_validator — magic-byte + size guards.

These run at the API boundary before any heavy parsing, so they're cheap and
don't need any RAG / OCR fixtures.
"""
from __future__ import annotations

import pytest

from app.utils.file_validator import (
    FileValidationError,
    SizeLimits,
    enforce_size_limit,
    validate_magic_bytes,
)

LIMITS = SizeLimits(pdf_mb=2, image_mb=1, docx_mb=1, text_mb=1)


@pytest.mark.unit
def test_pdf_magic_bytes_accepts_real_pdf_header() -> None:
    validate_magic_bytes(b"%PDF-1.7\n%...", "pdf")  # no raise


@pytest.mark.unit
def test_pdf_magic_bytes_rejects_renamed_file() -> None:
    with pytest.raises(FileValidationError, match="PDF"):
        validate_magic_bytes(b"PK\x03\x04zip-not-pdf", "pdf")


@pytest.mark.unit
def test_docx_magic_bytes_requires_zip_header() -> None:
    validate_magic_bytes(b"PK\x03\x04...", "docx")
    with pytest.raises(FileValidationError, match="DOCX"):
        validate_magic_bytes(b"%PDF-1.4 fake", "docx")


@pytest.mark.unit
def test_image_magic_bytes_accepts_png_jpeg_webp() -> None:
    validate_magic_bytes(b"\x89PNG\r\n\x1a\nrest", "image")
    validate_magic_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF", "image")
    validate_magic_bytes(b"RIFF\x00\x00\x00\x00WEBPVP8", "image")


@pytest.mark.unit
def test_image_magic_bytes_rejects_riff_without_webp() -> None:
    with pytest.raises(FileValidationError, match="WEBP"):
        validate_magic_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt", "image")


@pytest.mark.unit
def test_text_input_skips_magic_bytes() -> None:
    validate_magic_bytes(b"any bytes here", "text")  # no raise


@pytest.mark.unit
def test_empty_payload_rejected_for_binary_types() -> None:
    with pytest.raises(FileValidationError, match="Empty"):
        validate_magic_bytes(b"", "pdf")


@pytest.mark.unit
def test_size_limit_enforces_per_type_cap() -> None:
    one_mb_image = b"\x89PNG\r\n\x1a\n" + b"\x00" * (1024 * 1024 + 1)
    with pytest.raises(FileValidationError, match="image"):
        enforce_size_limit(one_mb_image, "image", LIMITS)


@pytest.mark.unit
def test_size_limit_passes_when_under_cap() -> None:
    small = b"\x89PNG\r\n\x1a\n" + b"\x00" * 1024
    enforce_size_limit(small, "image", LIMITS)  # no raise


@pytest.mark.unit
def test_size_limit_uses_text_default_for_unknown_type() -> None:
    # Defensive: an unknown type falls back to the text limit (smallest).
    payload = b"\x00" * (LIMITS.text_mb * 1024 * 1024 + 1)
    with pytest.raises(FileValidationError):
        enforce_size_limit(payload, "what-is-this", LIMITS)
