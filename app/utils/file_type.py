"""Detect file type from filename + content-type, restricted to the formats
listed in AGENTS.MD §4.2 (text, pdf, image).
"""

from __future__ import annotations

import os
from typing import Final

PDF_EXTS: Final = {".pdf"}
IMAGE_EXTS: Final = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}
TEXT_EXTS: Final = {".txt", ".md"}
DOCX_EXTS: Final = {".docx"}
DOCX_MIME: Final = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def detect_input_type(filename: str | None, content_type: str | None) -> str:
    name = (filename or "").lower()
    ext = os.path.splitext(name)[1]
    ct = (content_type or "").lower()

    if ext in PDF_EXTS or "pdf" in ct:
        return "pdf"
    if ext in DOCX_EXTS or ct == DOCX_MIME:
        return "docx"
    if ext in IMAGE_EXTS or ct.startswith("image/"):
        return "image"
    if ext in TEXT_EXTS or ct.startswith("text/"):
        return "text"
    raise ValueError(
        f"Unsupported file type: name={filename!r}, content_type={content_type!r}"
    )
