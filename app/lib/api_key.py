"""Generate, hash, and verify API keys.

Random keys carry ~256 bits of entropy, so SHA-256 is the right hash —
bcrypt-style work factors are wasted on inputs that aren't user passwords.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

KEY_BYTES = 32
PREFIX_LIVE = "sk_live_"
PREFIX_LEN = 16


def generate_raw_key() -> str:
    """Return a fresh raw API key. Show this to the caller exactly once."""
    body = secrets.token_urlsafe(KEY_BYTES)
    return f"{PREFIX_LIVE}{body}"


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def prefix_of(raw: str) -> str:
    return raw[:PREFIX_LEN]


def verify_key(raw: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_key(raw), expected_hash)
