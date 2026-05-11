"""DocxStrategy tests.

We build .docx files at runtime via python-docx so the suite has no binary
fixtures. Three shapes are covered:

  * **Paragraphs only**           — body text is preserved in document order.
  * **Paragraphs + tables**       — table rows are flattened with " | " and
                                    appear interleaved with paragraphs.
  * **Embedded images**           — image parts are extracted from the .docx
                                    zip and OCR'd via the injected adapter.
"""
from __future__ import annotations

import io

import pytest

from RAGOrchestrator.InputProcessor.DocxStrategy import DocxStrategy

docx_module = pytest.importorskip("docx")  # python-docx
Document = docx_module.Document  # type: ignore[attr-defined]


def _build_docx(builder) -> bytes:
    document = Document()
    builder(document)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_extracts_paragraphs_in_order(make_stub_ocr) -> None:
    def build(doc):
        doc.add_paragraph("Đoạn 1: giới thiệu.")
        doc.add_paragraph("Đoạn 2: nội dung chính.")
        doc.add_paragraph("")  # empty -> should be skipped
        doc.add_paragraph("Đoạn 3: kết luận.")

    docx_bytes = _build_docx(build)
    strategy = DocxStrategy(ocr_adapter=make_stub_ocr())
    out = await strategy.extract_text(docx_bytes)

    assert out.splitlines() == [
        "Đoạn 1: giới thiệu.",
        "Đoạn 2: nội dung chính.",
        "Đoạn 3: kết luận.",
    ]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_extracts_table_rows_flattened(make_stub_ocr) -> None:
    def build(doc):
        doc.add_paragraph("Trước bảng")
        table = doc.add_table(rows=2, cols=2)
        table.rows[0].cells[0].text = "Họ tên"
        table.rows[0].cells[1].text = "Chức vụ"
        table.rows[1].cells[0].text = "Nguyễn Văn A"
        table.rows[1].cells[1].text = "Trưởng phòng"
        doc.add_paragraph("Sau bảng")

    docx_bytes = _build_docx(build)
    strategy = DocxStrategy(ocr_adapter=make_stub_ocr())
    out = await strategy.extract_text(docx_bytes)

    lines = out.splitlines()
    assert lines[0] == "Trước bảng"
    assert "Họ tên | Chức vụ" in lines
    assert "Nguyễn Văn A | Trưởng phòng" in lines
    assert lines[-1] == "Sau bảng"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_runs_ocr_on_embedded_images(make_stub_ocr) -> None:
    from PIL import Image

    img_buf = io.BytesIO()
    Image.new("RGB", (50, 50), color=(255, 0, 0)).save(img_buf, format="PNG")
    img_buf.seek(0)

    def build(doc):
        doc.add_paragraph("Phần văn bản.")
        doc.add_picture(img_buf)

    docx_bytes = _build_docx(build)
    ocr = make_stub_ocr(lambda _b: "TEXT_FROM_IMAGE")
    strategy = DocxStrategy(ocr_adapter=ocr)

    out = await strategy.extract_text(docx_bytes)

    assert "Phần văn bản." in out
    assert "TEXT_FROM_IMAGE" in out
    assert len(ocr.calls) == 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_disabling_embedded_image_ocr(make_stub_ocr) -> None:
    from PIL import Image

    img_buf = io.BytesIO()
    Image.new("RGB", (50, 50), color=(0, 255, 0)).save(img_buf, format="PNG")
    img_buf.seek(0)

    def build(doc):
        doc.add_paragraph("Chỉ giữ text.")
        doc.add_picture(img_buf)

    docx_bytes = _build_docx(build)
    ocr = make_stub_ocr(lambda _b: "SHOULD_NOT_APPEAR")
    strategy = DocxStrategy(ocr_adapter=ocr, ocr_embedded_images=False)

    out = await strategy.extract_text(docx_bytes)

    assert "Chỉ giữ text." in out
    assert "SHOULD_NOT_APPEAR" not in out
    assert ocr.calls == []
