"""DOCX strategy — extract text from Word documents.

Two-pass extraction:

  1. **Body pass** — walk the document body element-by-element so paragraphs
     and tables come out in the same visual order they appear in the file
     (python-docx's `document.paragraphs` / `document.tables` lists are
     separate iterables and lose interleaving). Tables are flattened with
     a `" | "` separator per row.
  2. **Embedded image OCR pass** (optional, default on) — read the underlying
     ZIP and extract any image part under `word/media/`, then OCR each via the
     shared OCRAdapter **in parallel** (bounded by `ocr_concurrency`). This
     catches scans / stamps / diagrams that hold text.

Out of scope (per ProjectAdvance §8 staging):
  * editing the file or preserving rich formatting
  * macro / .doc legacy support
  * complex layout (text frames, SmartArt, embedded objects)
"""
from __future__ import annotations

import asyncio
import io
import logging
import zipfile
from typing import Iterable, Union

from RAGOrchestrator.Adapters.ocr_adapter import OCRAdapter
from RAGOrchestrator.InputProcessor import InputStrategy

logger = logging.getLogger(__name__)

_IMAGE_EXT_WHITELIST = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}


class DocxStrategy(InputStrategy):
    def __init__(
        self,
        ocr_adapter: OCRAdapter | None = None,
        ocr_embedded_images: bool = True,
        ocr_concurrency: int = 4,
    ) -> None:
        self._ocr = ocr_adapter
        self._ocr_embedded_images = ocr_embedded_images and ocr_adapter is not None
        self._ocr_semaphore = asyncio.Semaphore(max(1, ocr_concurrency))

    async def extract_text(self, input_data: Union[bytes, str]) -> str:
        docx_bytes = await _coerce_bytes(input_data)
        body_text = self._extract_body_text(docx_bytes)
        if not self._ocr_embedded_images:
            return body_text

        ocr_chunks = await self._extract_image_ocr(docx_bytes)
        if not ocr_chunks:
            return body_text
        parts = [body_text] if body_text else []
        parts.extend(ocr_chunks)
        return "\n\n".join(part for part in parts if part)

    def _extract_body_text(self, docx_bytes: bytes) -> str:
        # Lazy import — keep service boot working even if python-docx missing.
        from docx import Document  # type: ignore[import-not-found]

        document = Document(io.BytesIO(docx_bytes))
        lines: list[str] = []
        for chunk in _iter_block_text(document):
            stripped = chunk.strip()
            if stripped:
                lines.append(stripped)
        return "\n".join(lines)

    async def _extract_image_ocr(self, docx_bytes: bytes) -> list[str]:
        assert self._ocr is not None  # guarded in __init__
        try:
            images = _extract_image_parts(docx_bytes)
        except zipfile.BadZipFile as exc:
            logger.warning("DOCX file is not a valid zip: %s", exc)
            return []
        if not images:
            return []

        async def _one(name: str, data: bytes) -> str:
            async with self._ocr_semaphore:
                try:
                    text = (await self._ocr.image_to_text(data)).strip()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("OCR failed for embedded DOCX image %s: %s", name, exc)
                    return ""
                return text

        # gather preserves order, so OCR output appears in the same order as
        # the images sit in the zip — stable for callers comparing diffs.
        results = await asyncio.gather(*(_one(n, d) for n, d in images))
        return [r for r in results if r]


def _iter_block_text(document: object) -> Iterable[str]:
    """Yield text per body element (paragraph or table) in document order.

    python-docx exposes `document.element.body` as the underlying lxml node;
    we iterate its children and dispatch by tag local-name.
    """
    body = document.element.body  # type: ignore[attr-defined]
    paragraphs_by_id = {id(p._p): p for p in document.paragraphs}  # type: ignore[attr-defined]
    tables_by_id = {id(t._tbl): t for t in document.tables}  # type: ignore[attr-defined]

    for child in body.iterchildren():
        tag = _local_name(child.tag)
        if tag == "p":
            paragraph = paragraphs_by_id.get(id(child))
            if paragraph is not None and paragraph.text:
                yield paragraph.text
        elif tag == "tbl":
            table = tables_by_id.get(id(child))
            if table is None:
                continue
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                row_text = " | ".join(cell for cell in cells if cell)
                if row_text:
                    yield row_text


def _local_name(tag: str) -> str:
    # lxml element tags look like "{http://...}p" — strip the namespace.
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _extract_image_parts(docx_bytes: bytes) -> list[tuple[str, bytes]]:
    images: list[tuple[str, bytes]] = []
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        for name in zf.namelist():
            if not name.startswith("word/media/"):
                continue
            ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
            if ext not in _IMAGE_EXT_WHITELIST:
                continue
            try:
                data = zf.read(name)
            except KeyError:
                continue
            if data:
                images.append((name, data))
    return images


async def _coerce_bytes(input_data: Union[bytes, str]) -> bytes:
    if isinstance(input_data, bytes):
        return input_data
    if isinstance(input_data, str):
        with open(input_data, "rb") as fh:
            return fh.read()
    raise TypeError(  # pragma: no cover - defensive
        f"DocxStrategy expected bytes or path str, got {type(input_data).__name__}"
    )
