"""Unit tests for app.utils.text_cleaner — the document normalization layer.

Tests focus on Vietnamese-specific behaviors that the previous (whitespace-only)
implementation did not handle: NFC normalization, dehyphenation across line
breaks, repeated header/footer dedup across "pages".
"""
from __future__ import annotations

import unicodedata

import pytest

from app.utils.text_cleaner import clean_text


@pytest.mark.unit
def test_returns_empty_for_empty_input() -> None:
    assert clean_text("") == ""


@pytest.mark.unit
def test_normalizes_to_nfc() -> None:
    nfd = unicodedata.normalize("NFD", "Tiếng Việt")
    out = clean_text(nfd)
    assert unicodedata.is_normalized("NFC", out)
    assert out == "Tiếng Việt"


@pytest.mark.unit
def test_strips_zero_width_and_soft_hyphen() -> None:
    raw = "a​b‌c﻿d­e"
    assert clean_text(raw) == "abcde"


@pytest.mark.unit
def test_dehyphenates_word_break() -> None:
    # Common artifact when a PDF wraps a word at end of line.
    assert clean_text("hợp-\ntác") == "hợptác"


@pytest.mark.unit
def test_does_not_dehyphenate_real_hyphens() -> None:
    # No newline -> not a wrap, leave alone.
    assert clean_text("e-mail") == "e-mail"


@pytest.mark.unit
def test_collapses_inline_whitespace() -> None:
    assert clean_text("a   b\t\tc") == "a b c"


@pytest.mark.unit
def test_collapses_three_or_more_newlines() -> None:
    assert clean_text("a\n\n\n\nb") == "a\n\nb"


@pytest.mark.unit
def test_dedupes_adjacent_identical_lines() -> None:
    # Hybrid PDFs sometimes yield the same line twice when native + OCR overlap.
    assert clean_text("xin chào\nxin chào\nbạn") == "xin chào\nbạn"


@pytest.mark.unit
def test_drops_repeated_header_and_footer_across_pages() -> None:
    pages = [
        "CÔNG TY ABC\nNội dung trang 1\nTrang 1/4",
        "CÔNG TY ABC\nNội dung trang 2\nTrang 2/4",
        "CÔNG TY ABC\nNội dung trang 3\nTrang 3/4",
        "CÔNG TY ABC\nNội dung trang 4\nTrang 4/4",
    ]
    out = clean_text("\n\n".join(pages))
    assert "CÔNG TY ABC" not in out
    # Page numbers are unique per page, so they survive (they're not "repeated").
    assert "Trang 1/4" in out
    for i in range(1, 5):
        assert f"Nội dung trang {i}" in out


@pytest.mark.unit
def test_keeps_header_when_below_repeat_threshold() -> None:
    # 2 pages — below the dedup threshold; header is kept.
    pages = ["HEADER\nbody1", "HEADER\nbody2"]
    out = clean_text("\n\n".join(pages))
    assert out.count("HEADER") == 2


@pytest.mark.unit
def test_is_idempotent() -> None:
    raw = "  Tiếng​ Việt  \n\n\n  hello-\nworld  "
    once = clean_text(raw)
    twice = clean_text(once)
    assert once == twice
