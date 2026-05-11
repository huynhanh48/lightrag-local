"""Heuristics for judging extracted-text quality.

Used by `PDFStrategy` to decide whether the native PyMuPDF text layer is
trustworthy. PDFs with broken font CMaps return strings full of private-use
codepoints or U+FFFD replacement chars — `len(text)` looks fine but the
content is garbage. We detect that by measuring how many characters are
"useful" (letters / digits / common punctuation / whitespace).

The threshold is intentionally loose: we want to keep noisy-but-readable
Vietnamese OCR output (tone marks, mixed Latin) and only reject text that's
mostly junk codepoints.
"""

from __future__ import annotations

import unicodedata

# Ratio of "useful" chars below which we declare the text to be garbage.
_GARBAGE_RATIO_THRESHOLD = 0.5
# Below this length we don't apply the ratio check — short strings are too
# noisy to judge reliably (one stray char can flip the ratio).
_MIN_LEN_FOR_RATIO = 20


def looks_like_garbage_text(text: str) -> bool:
    if not text:
        return False
    sample = text[:2000]
    if len(sample) < _MIN_LEN_FOR_RATIO:
        return False

    useful = 0
    total = 0
    for ch in sample:
        if ch.isspace():
            # Whitespace is neutral — don't count it either way.
            continue
        total += 1
        if _is_useful_char(ch):
            useful += 1

    if total == 0:
        return False
    ratio = useful / total
    return ratio < _GARBAGE_RATIO_THRESHOLD


_REPLACEMENT_CHAR = "�"


def _is_useful_char(ch: str) -> bool:
    if ch == _REPLACEMENT_CHAR:
        # Canonical "could not decode" marker — never useful.
        return False
    if ch.isalnum():
        return True
    cat = unicodedata.category(ch)
    # Common punctuation categories. Symbols (So/Sm/Sc) are deliberately NOT
    # marked useful: real Vietnamese / English text is rarely dominated by
    # symbols, and U+FFFD itself is `So`. Co (private-use) and Cn (unassigned)
    # are the giveaway markers of a broken-CMap PDF — both excluded.
    if cat.startswith("P"):
        return True
    return False
