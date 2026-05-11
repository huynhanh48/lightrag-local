"""Standalone OCR test runner — no FastAPI, no DB, no LightRAG.

Loads documents/python-doc.pdf (override with --file), runs the same
`PDFStrategy` the upload pipeline uses, and prints per-page diagnostics so
you can see exactly which engine handled each image and how long it took.

Usage:
    python scripts/test_ocr_pdf.py
    python scripts/test_ocr_pdf.py --file documents/python.pdf
    python scripts/test_ocr_pdf.py --primary easyocr --concurrency 2
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
import time
from pathlib import Path

# Make `RAGOrchestrator` + `app` imports work when running from the repo root.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from RAGOrchestrator.Adapters.ocr_adapter import build_default_ocr_adapter
from RAGOrchestrator.Adapters.pdf_adapter import PDFAdapter
from app.utils.text_quality import looks_like_garbage_text


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-5s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


async def run(args: argparse.Namespace) -> int:
    pdf_path = Path(args.file).resolve()
    if not pdf_path.is_file():
        print(f"PDF not found: {pdf_path}", file=sys.stderr)
        return 2

    pdf_bytes = pdf_path.read_bytes()
    print(f"Loaded {pdf_path.name} ({len(pdf_bytes):,} bytes)\n")

    ocr = build_default_ocr_adapter(
        primary=args.primary,
        languages_paddle=os.getenv("OCR_PADDLE_LANG", "vi"),
        languages_tesseract=os.getenv("OCR_TESSERACT_LANG", "vie+eng"),
        languages_easyocr=("vi", "en"),
        use_gpu=os.getenv("OCR_USE_GPU", "false").lower() == "true",
        min_chars=int(os.getenv("OCR_MIN_CHARS", "5")),
    )
    pdf = PDFAdapter(max_pages=int(os.getenv("MAX_PDF_PAGES", "200")))

    pages = await pdf.extract_pages(pdf_bytes)
    print(f"PDF has {len(pages)} page(s). Starting per-page extraction...\n")

    total_native_chars = 0
    total_ocr_chars = 0
    total_images = 0
    grand_t0 = time.perf_counter()

    for page in pages:
        page_t0 = time.perf_counter()
        native = (page.text or "").strip()
        garbage = bool(native and looks_like_garbage_text(native))
        if garbage:
            native = ""

        # Embedded-image OCR
        try:
            images = await pdf.extract_embedded_images(pdf_bytes, page.index)
        except Exception as exc:  # noqa: BLE001
            print(f"  page={page.index} extract_embedded_images error: {exc}")
            images = []

        ocr_chunks: list[tuple[int, str, float, str]] = []  # xref, text, secs, engine
        for img in images:
            ocr_t0 = time.perf_counter()
            try:
                result = await ocr.image_to_result(img.data)
            except Exception as exc:  # noqa: BLE001
                print(f"  page={page.index} xref={img.xref} OCR FAILED: {exc}")
                continue
            text = (result.text or "").strip()
            engine = result.engine or "?"
            ocr_chunks.append((img.xref, text, time.perf_counter() - ocr_t0, engine))

        ocr_chars = sum(len(t) for _, t, _, _ in ocr_chunks)

        # Whole-page fallback if no native text + no embedded image text
        whole_page_chars = 0
        whole_page_engine = None
        if not native and not ocr_chunks:
            try:
                img_bytes = await pdf.render_page_image(pdf_bytes, page.index)
                result = await ocr.image_to_result(img_bytes)
                whole_page_text = (result.text or "").strip()
                whole_page_engine = result.engine or "?"
                whole_page_chars = len(whole_page_text)
            except Exception as exc:  # noqa: BLE001
                print(f"  page={page.index} whole-page OCR error: {exc}")

        elapsed = time.perf_counter() - page_t0
        total_native_chars += len(native)
        total_ocr_chars += ocr_chars + whole_page_chars
        total_images += len(images)

        # Summary line per page
        if native or ocr_chunks:
            extras = []
            if garbage:
                extras.append("native=GARBAGE")
            else:
                extras.append(f"native={len(native)}c")
            extras.append(f"images={len(images)}")
            if ocr_chunks:
                engines = ",".join(sorted({e for _, _, _, e in ocr_chunks}))
                extras.append(f"ocr={ocr_chars}c via {engines}")
            print(f"page={page.index:>3}  ({elapsed:5.2f}s)  " + "  ".join(extras))
        elif whole_page_chars:
            print(
                f"page={page.index:>3}  ({elapsed:5.2f}s)  "
                f"whole-page-render={whole_page_chars}c via {whole_page_engine}"
            )
        else:
            print(f"page={page.index:>3}  ({elapsed:5.2f}s)  EMPTY")

        if args.verbose:
            for xref, text, secs, engine in ocr_chunks:
                snippet = text.replace("\n", " ")[:80]
                print(f"    xref={xref} engine={engine} ({secs:.2f}s)  {snippet!r}")

    total_elapsed = time.perf_counter() - grand_t0
    print(
        f"\nTotal: {len(pages)} page(s), {total_images} embedded image(s) OCR'd, "
        f"native={total_native_chars:,}c, ocr={total_ocr_chars:,}c "
        f"in {total_elapsed:.2f}s"
    )
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--file",
        default=str(ROOT / "documents" / "python-doc.pdf"),
        help="PDF path (default: documents/python-doc.pdf)",
    )
    p.add_argument(
        "--primary",
        default=os.getenv("OCR_PRIMARY", "tesseract"),
        choices=["paddleocr", "tesseract", "easyocr"],
        help="Primary OCR engine",
    )
    p.add_argument(
        "-v", "--verbose", action="store_true", help="Print OCR text snippet per image"
    )
    return p.parse_args()


if __name__ == "__main__":
    _configure_logging()
    sys.exit(asyncio.run(run(parse_args())))
