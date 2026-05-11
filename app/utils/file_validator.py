"""File content validation — magic-byte + size checks at the API boundary.

Extension and Content-Type are caller-controlled and trivial to spoof, so we
also sniff the first few bytes (the format's "magic number"). This is cheap
and catches:
  * file uploaded with `.pdf` extension that is actually a zip / executable
  * .docx upload that is actually a renamed .doc binary
  * image uploads with mismatched headers

Keep this layer dumb: we only assert "the bytes look like the declared type".
Deeper structural checks (PDF page count, DOCX zip integrity) live in the
adapters that actually parse the file.
"""

from __future__ import annotations

from dataclasses import dataclass


# Per-type size limits in MB. PDFs can legitimately be large (scanned docs);
# images and DOCX should not be. Overrideable via env (see Settings).
@dataclass(frozen=True)
class SizeLimits:
    pdf_mb: int
    image_mb: int
    docx_mb: int
    text_mb: int

    def for_type(self, input_type: str) -> int:
        return {
            "pdf": self.pdf_mb,
            "image": self.image_mb,
            "docx": self.docx_mb,
            "text": self.text_mb,
        }.get(input_type, self.text_mb)


# Magic-byte signatures.
_PDF_MAGIC = b"%PDF-"
# DOCX is a zip — the zip local-file-header signature.
_ZIP_MAGIC = b"PK\x03\x04"
# Images: cover the formats listed in IMAGE_EXTS.
_IMAGE_MAGICS: tuple[bytes, ...] = (
    b"\x89PNG\r\n\x1a\n",  # PNG
    b"\xff\xd8\xff",  # JPEG
    b"GIF87a",  # GIF (rare, accepted)
    b"GIF89a",
    b"BM",  # BMP
    b"II*\x00",  # TIFF (little-endian)
    b"MM\x00*",  # TIFF (big-endian)
    b"RIFF",  # WEBP starts with "RIFF....WEBP"
)


class FileValidationError(ValueError):
    """Raised when a file's content does not match the declared input type."""


def validate_magic_bytes(payload: bytes, input_type: str) -> None:
    """Raise FileValidationError if `payload` does not look like `input_type`.

    `text` inputs are decoded UTF-8; we don't enforce a magic for them since
    plain text has no fixed signature.
    """
    if input_type == "text":
        return
    if not payload:
        raise FileValidationError("Empty file.")

    head = payload[:16]

    if input_type == "pdf":
        if not head.startswith(_PDF_MAGIC):
            raise FileValidationError(
                "File does not look like a PDF (missing %PDF- header)."
            )
        return

    if input_type == "docx":
        if not head.startswith(_ZIP_MAGIC):
            raise FileValidationError(
                "File does not look like a DOCX (missing zip header)."
            )
        return

    if input_type == "image":
        if head.startswith(b"RIFF") and b"WEBP" not in payload[:32]:
            # RIFF container can be WAV/AVI too — require WEBP marker.
            raise FileValidationError("RIFF container is not a WEBP image.")
        if not any(head.startswith(magic) for magic in _IMAGE_MAGICS):
            raise FileValidationError(
                "File does not look like a supported image (PNG/JPEG/BMP/TIFF/WEBP/GIF)."
            )
        return

    # Unknown declared type — defensive; routers should never reach this branch.
    raise FileValidationError(f"Unknown input type for validation: {input_type!r}")


def enforce_size_limit(payload: bytes, input_type: str, limits: SizeLimits) -> None:
    max_mb = limits.for_type(input_type)
    max_bytes = max_mb * 1024 * 1024
    if len(payload) > max_bytes:
        raise FileValidationError(
            f"File exceeds {max_mb} MB limit for {input_type!r} input."
        )
