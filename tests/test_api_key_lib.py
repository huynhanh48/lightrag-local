"""Unit tests for app.lib.api_key — generate / hash / verify."""

from __future__ import annotations

import pytest

from app.lib.api_key import (
    PREFIX_LEN,
    PREFIX_LIVE,
    generate_raw_key,
    hash_key,
    prefix_of,
    verify_key,
)


@pytest.mark.unit
def test_generated_key_starts_with_live_prefix() -> None:
    raw = generate_raw_key()
    assert raw.startswith(PREFIX_LIVE)
    assert len(raw) > PREFIX_LEN


@pytest.mark.unit
def test_generated_keys_are_unique() -> None:
    keys = {generate_raw_key() for _ in range(50)}
    assert len(keys) == 50


@pytest.mark.unit
def test_hash_is_deterministic_and_64_chars() -> None:
    raw = "sk_live_example"
    assert hash_key(raw) == hash_key(raw)
    assert len(hash_key(raw)) == 64


@pytest.mark.unit
def test_verify_accepts_matching_hash() -> None:
    raw = generate_raw_key()
    assert verify_key(raw, hash_key(raw)) is True


@pytest.mark.unit
def test_verify_rejects_wrong_hash() -> None:
    raw = generate_raw_key()
    assert verify_key(raw, "0" * 64) is False


@pytest.mark.unit
def test_prefix_is_first_n_chars() -> None:
    raw = generate_raw_key()
    assert prefix_of(raw) == raw[:PREFIX_LEN]
