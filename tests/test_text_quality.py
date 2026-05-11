"""Tests for app.utils.text_quality.looks_like_garbage_text."""
from __future__ import annotations

import pytest

from app.utils.text_quality import looks_like_garbage_text


@pytest.mark.unit
def test_empty_is_not_garbage() -> None:
    assert looks_like_garbage_text("") is False


@pytest.mark.unit
def test_short_strings_skip_check() -> None:
    # Below the min length threshold we don't trust the ratio.
    assert looks_like_garbage_text("ab�") is False


@pytest.mark.unit
def test_clean_vietnamese_is_not_garbage() -> None:
    text = "Đây là một đoạn văn bản tiếng Việt bình thường, có dấu và đầy đủ."
    assert looks_like_garbage_text(text) is False


@pytest.mark.unit
def test_clean_english_is_not_garbage() -> None:
    text = "The quick brown fox jumps over the lazy dog. " * 3
    assert looks_like_garbage_text(text) is False


@pytest.mark.unit
def test_replacement_char_dominated_text_is_garbage() -> None:
    # Broken-CMap PDFs commonly emit U+FFFD for unmapped glyphs.
    text = "�" * 50 + "abc"
    assert looks_like_garbage_text(text) is True


@pytest.mark.unit
def test_private_use_dominated_text_is_garbage() -> None:
    # Private-use area chars are the other classic broken-CMap symptom.
    text = "" * 30 + " hello world"
    assert looks_like_garbage_text(text) is True


@pytest.mark.unit
def test_text_with_punctuation_is_not_garbage() -> None:
    # Sanity: punctuation-heavy real text shouldn't be flagged.
    text = "1. Mục đích: đảm bảo... 2. Phạm vi: A, B, C — D/E. (See §3.)"
    assert looks_like_garbage_text(text) is False
