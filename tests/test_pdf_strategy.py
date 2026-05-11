"""PDFStrategy hybrid-extraction tests.

We synthesize PDFs at runtime via PyMuPDF so the test suite has no binary
fixtures to maintain. Three shapes are covered:

  * **Text-native PDF**          — PyMuPDF returns text; OCR stub is never called.
  * **Scanned PDF** (image-only) — page text is empty; whole-page render fallback fires.
  * **Mixed PDF**                — page has both native text and an embedded image,
                                   strategy must combine native text + OCR'd image text.
"""
from __future__ import annotations

import io

import fitz  # PyMuPDF
import pytest
from PIL import Image, ImageDraw

from RAGOrchestrator.Adapters.pdf_adapter import PDFAdapter, PDFTooLargeError
from RAGOrchestrator.InputProcessor.PDFStrategy import PDFStrategy


def _png_bytes(label: str) -> bytes:
    img = Image.new("RGB", (200, 80), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((10, 30), label, fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_text_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 100), text, fontsize=14)
    out = doc.tobytes()
    doc.close()
    return out


def _make_scanned_pdf(label_png: bytes) -> bytes:
    """No text layer at all — PyMuPDF will return empty text per page."""
    doc = fitz.open()
    page = doc.new_page()
    rect = fitz.Rect(50, 50, 550, 250)
    page.insert_image(rect, stream=label_png)
    out = doc.tobytes()
    doc.close()
    return out


def _make_mixed_pdf(text: str, label_png: bytes) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 100), text, fontsize=14)
    rect = fitz.Rect(50, 200, 550, 400)
    page.insert_image(rect, stream=label_png)
    out = doc.tobytes()
    doc.close()
    return out


@pytest.mark.unit
@pytest.mark.asyncio
async def test_text_native_pdf_does_not_invoke_ocr(make_stub_ocr) -> None:
    pdf_bytes = _make_text_pdf(
        "Hợp đồng dịch vụ số 123 - đây là phần văn bản gốc."
    )
    ocr = make_stub_ocr(lambda _b: "SHOULD NOT BE CALLED")
    strategy = PDFStrategy(pdf_adapter=PDFAdapter(), ocr_adapter=ocr)

    out = await strategy.extract_text(pdf_bytes)

    assert "Hợp đồng dịch vụ số 123" in out
    assert ocr.calls == [], "OCR must not run when native text is sufficient and no embedded images exist"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_scanned_pdf_falls_back_to_whole_page_render(make_stub_ocr) -> None:
    pdf_bytes = _make_scanned_pdf(_png_bytes("scanned"))
    ocr = make_stub_ocr(lambda _b: "OCR_TEXT_FROM_SCAN")
    strategy = PDFStrategy(pdf_adapter=PDFAdapter(), ocr_adapter=ocr)

    out = await strategy.extract_text(pdf_bytes)

    # Either embedded-image OCR or whole-page render should have produced text.
    assert "OCR_TEXT_FROM_SCAN" in out
    assert ocr.calls, "OCR must fire for an image-only scanned page"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_mixed_pdf_merges_native_and_ocr_text(make_stub_ocr) -> None:
    pdf_bytes = _make_mixed_pdf(
        text="Phần văn bản gốc của trang 1.",
        label_png=_png_bytes("OCR_FROM_IMAGE"),
    )
    ocr = make_stub_ocr(lambda _b: "OCR_FROM_IMAGE")
    strategy = PDFStrategy(pdf_adapter=PDFAdapter(), ocr_adapter=ocr)

    out = await strategy.extract_text(pdf_bytes)

    assert "Phần văn bản gốc của trang 1." in out
    assert "OCR_FROM_IMAGE" in out
    # At least one OCR call (the embedded image), and we should NOT have
    # also rendered the whole page since native text was present.
    assert len(ocr.calls) >= 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_page_cap_rejects_oversized_pdf(make_stub_ocr) -> None:
    # Build a 4-page PDF, then run with max_pages=2.
    doc = fitz.open()
    for _ in range(4):
        page = doc.new_page()
        page.insert_text((50, 100), "trang", fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()

    strategy = PDFStrategy(
        pdf_adapter=PDFAdapter(max_pages=2),
        ocr_adapter=make_stub_ocr(),
    )
    with pytest.raises(PDFTooLargeError, match="4 pages"):
        await strategy.extract_text(pdf_bytes)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_disabling_embedded_image_ocr_skips_image_pass(make_stub_ocr) -> None:
    pdf_bytes = _make_mixed_pdf(
        text="Văn bản đủ dài, không cần OCR ảnh.",
        label_png=_png_bytes("HIDDEN_IN_IMAGE"),
    )
    ocr = make_stub_ocr(lambda _b: "HIDDEN_IN_IMAGE")
    strategy = PDFStrategy(
        pdf_adapter=PDFAdapter(),
        ocr_adapter=ocr,
        ocr_embedded_images=False,
    )

    out = await strategy.extract_text(pdf_bytes)

    assert "Văn bản đủ dài" in out
    assert "HIDDEN_IN_IMAGE" not in out
    assert ocr.calls == []
