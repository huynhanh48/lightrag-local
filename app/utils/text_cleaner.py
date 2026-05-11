"""Document normalization layer.

Runs **last** in the input pipeline, after every Strategy returns its raw
extracted text and before the text is handed to LightRAG (search/index).

Design goals (Vietnamese-aware):

  * **NFC normalization** — Vietnamese diacritics survive PDF/DOCX/OCR pipelines
    in mixed forms (NFD, NFKC, "ǎ"-style legacy). LightRAG embeddings and
    BM25-style lookups require a canonical composed form.
  * **Strip control / zero-width** characters that some OCR engines and DOCX
    files inject (\\u200b, \\ufeff, soft hyphen \\xad, …).
  * **Dehyphenation** of word-break hyphens at line ends ("hợp-\\ntác" -> "hợptác").
  * **Whitespace collapsing** (existing behavior preserved).
  * **Header / footer dedup** — when the same first/last line repeats across
    several "pages" (paragraphs separated by blank lines), drop those lines.
  * **Adjacent-line dedup** — OCR + native-text hybrids can produce duplicated
    lines on the same page; we drop consecutive identical lines.

All steps are pure functions over `str` so the pipeline stays composable and
testable.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

# Whitespace inside a single line. `[^\S\n]` is "whitespace minus newline",
# which under re.UNICODE (the default in Python 3) matches every Unicode
# whitespace category — NBSP (U+00A0), thin space (U+2009), narrow NBSP
# (U+202F), ideographic space (U+3000), etc. — common in Vietnamese OCR
# output and DOCX exports.
_INLINE_WS = re.compile(r"[^\S\n]+")
# Three or more consecutive newlines collapse to a paragraph break.
_MULTI_NEWLINE = re.compile(r"\n{3,}")
# Word-break hyphen at end of line: "abc-\nxyz" -> "abcxyz".
# Conservative: only when both sides are word characters (handles Vietnamese letters).
_LINE_BREAK_HYPHEN = re.compile(r"(\w)-\n(\w)", flags=re.UNICODE)
# Zero-width and BOM-like characters that survive copy/paste and OCR.
_ZERO_WIDTH = re.compile(r"[​-‏‪-‮⁠﻿]")
# Soft hyphen — invisible, breaks downstream tokenization.
_SOFT_HYPHEN = "­"
# Pages are commonly separated by a blank line in our extracted output.
_PAGE_SEPARATOR = "\n\n"
# Min number of repetitions required before a line is considered header/footer.
_HEADER_FOOTER_MIN_REPEATS = 3


def clean_text(text: str) -> str:
    """Apply the full normalization pipeline. Idempotent."""
    if not text:
        return ""
    text = _normalize_unicode(text)
    text = _strip_invisibles(text)
    text = _normalize_line_endings(text)
    text = _dehyphenate_line_breaks(text)
    text = _drop_repeated_headers_footers(text)
    text = _collapse_whitespace(text)
    text = _dedupe_adjacent_lines(text)
    return text.strip()


def _normalize_unicode(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _strip_invisibles(text: str) -> str:
    text = text.replace(_SOFT_HYPHEN, "")
    text = _ZERO_WIDTH.sub("", text)
    # Remove other Cc (control) chars except \n and \t.
    return "".join(
        ch for ch in text if ch in ("\n", "\t") or unicodedata.category(ch) != "Cc"
    )


def _normalize_line_endings(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _dehyphenate_line_breaks(text: str) -> str:
    return _LINE_BREAK_HYPHEN.sub(r"\1\2", text)


def _collapse_whitespace(text: str) -> str:
    text = _INLINE_WS.sub(" ", text)
    text = _MULTI_NEWLINE.sub("\n\n", text)
    # Trim trailing spaces on each line.
    return "\n".join(line.rstrip() for line in text.split("\n"))


def _dedupe_adjacent_lines(text: str) -> str:
    out: list[str] = []
    prev: str | None = None
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped and stripped == prev:
            continue
        out.append(line)
        prev = stripped if stripped else None
    return "\n".join(out)


def _drop_repeated_headers_footers(text: str) -> str:
    """Drop the first/last line of each "page" if it repeats across pages.

    Pages are detected by the page-separator (a blank line) introduced by
    PDFStrategy when joining per-page text. If the document has fewer than
    `_HEADER_FOOTER_MIN_REPEATS` pages, this is a no-op.
    """
    pages = text.split(_PAGE_SEPARATOR)
    if len(pages) < _HEADER_FOOTER_MIN_REPEATS:
        return text

    first_lines: list[str] = []
    last_lines: list[str] = []
    for page in pages:
        lines = [ln.strip() for ln in page.split("\n") if ln.strip()]
        if lines:
            first_lines.append(lines[0])
            last_lines.append(lines[-1])

    repeated_headers = _frequent_lines(first_lines)
    repeated_footers = _frequent_lines(last_lines)
    if not repeated_headers and not repeated_footers:
        return text

    cleaned_pages: list[str] = []
    for page in pages:
        cleaned_pages.append(
            _strip_page_header_footer(page, repeated_headers, repeated_footers)
        )
    return _PAGE_SEPARATOR.join(cleaned_pages)


def _frequent_lines(candidates: list[str]) -> set[str]:
    counter = Counter(candidates)
    return {
        line
        for line, count in counter.items()
        if count >= _HEADER_FOOTER_MIN_REPEATS and len(line) <= 200
    }


def _strip_page_header_footer(page: str, headers: set[str], footers: set[str]) -> str:
    lines = page.split("\n")
    # Find first non-empty line index; drop it if header.
    for i, line in enumerate(lines):
        if line.strip():
            if line.strip() in headers:
                lines[i] = ""
            break
    # Find last non-empty line index; drop it if footer.
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip():
            if lines[i].strip() in footers:
                lines[i] = ""
            break
    return "\n".join(lines)
