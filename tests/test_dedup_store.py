"""Tests for DocumentDedupStore — per-workspace SHA-256 dedup."""
from __future__ import annotations

import asyncio
import json

import pytest

from RAGOrchestrator.HandlePiple.DocumentDedupStore import (
    DocumentDedupStore,
    hash_text,
)


@pytest.mark.unit
def test_hash_text_is_deterministic() -> None:
    assert hash_text("xin chào") == hash_text("xin chào")
    assert hash_text("a") != hash_text("b")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_first_seen_is_not_duplicate(tmp_path) -> None:
    store = DocumentDedupStore(storage_root=str(tmp_path))
    h = hash_text("hello")
    assert await store.is_duplicate("ws", h) is False


@pytest.mark.unit
@pytest.mark.asyncio
async def test_remembered_hash_is_duplicate(tmp_path) -> None:
    store = DocumentDedupStore(storage_root=str(tmp_path))
    h = hash_text("hello")
    await store.remember("ws", h)
    assert await store.is_duplicate("ws", h) is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_dedup_is_workspace_scoped(tmp_path) -> None:
    store = DocumentDedupStore(storage_root=str(tmp_path))
    h = hash_text("hello")
    await store.remember("ws_a", h)
    # Same hash, different workspace -> still considered new.
    assert await store.is_duplicate("ws_b", h) is False


@pytest.mark.unit
@pytest.mark.asyncio
async def test_persisted_to_disk_and_reloads(tmp_path) -> None:
    store = DocumentDedupStore(storage_root=str(tmp_path))
    h = hash_text("hello")
    await store.remember("ws", h)

    # New instance pointing at the same dir should read the saved JSON.
    store2 = DocumentDedupStore(storage_root=str(tmp_path))
    assert await store2.is_duplicate("ws", h) is True

    # Underlying file is well-formed JSON.
    saved = json.loads((tmp_path / "ws" / "seen_hashes.json").read_text())
    assert h in saved


@pytest.mark.unit
@pytest.mark.asyncio
async def test_remember_is_idempotent(tmp_path) -> None:
    store = DocumentDedupStore(storage_root=str(tmp_path))
    h = hash_text("hello")
    await store.remember("ws", h)
    await store.remember("ws", h)
    saved = json.loads((tmp_path / "ws" / "seen_hashes.json").read_text())
    assert saved.count(h) == 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_concurrent_remembers_do_not_corrupt_file(tmp_path) -> None:
    store = DocumentDedupStore(storage_root=str(tmp_path))
    hashes = [hash_text(f"doc-{i}") for i in range(10)]
    await asyncio.gather(*(store.remember("ws", h) for h in hashes))
    saved = set(json.loads((tmp_path / "ws" / "seen_hashes.json").read_text()))
    assert saved == set(hashes)
