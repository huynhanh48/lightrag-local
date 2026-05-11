"""Per-workspace deduplication of indexed documents.

Each workspace owns a `seen_hashes.json` file under its storage dir, holding
the SHA-256 digests of every cleaned-text document we've already inserted.
Before insert, the UpdateDocumentPipeline asks the store; if the hash is
known, the insert is skipped and the response carries `status="skipped_duplicate"`.

Why hash *cleaned* text and not raw bytes:
  * Re-uploading the same PDF with different metadata (different filename,
    OCR re-run, render DPI change) still maps to the same content hash.
  * `clean_text` is idempotent and Vietnamese-aware, so two visually-identical
    documents collapse to the same digest even if one is NFC and the other NFD.

The store is async-safe via a per-instance `asyncio.Lock` — multiple admin
uploads to the same workspace cannot race the JSON file.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class DocumentDedupStore:
    """File-backed set of seen content hashes per workspace."""

    def __init__(self, storage_root: str) -> None:
        self._storage_root = storage_root
        self._locks: dict[str, asyncio.Lock] = {}
        self._cache: dict[str, set[str]] = {}

    def _path_for(self, workspace: str) -> Path:
        return Path(self._storage_root) / workspace / "seen_hashes.json"

    def _lock_for(self, workspace: str) -> asyncio.Lock:
        lock = self._locks.get(workspace)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[workspace] = lock
        return lock

    async def is_duplicate(self, workspace: str, content_hash: str) -> bool:
        async with self._lock_for(workspace):
            seen = await self._load(workspace)
            return content_hash in seen

    async def remember(self, workspace: str, content_hash: str) -> None:
        async with self._lock_for(workspace):
            seen = await self._load(workspace)
            if content_hash in seen:
                return
            seen.add(content_hash)
            await self._save(workspace, seen)

    async def _load(self, workspace: str) -> set[str]:
        cached = self._cache.get(workspace)
        if cached is not None:
            return cached
        path = self._path_for(workspace)
        if not path.exists():
            self._cache[workspace] = set()
            return self._cache[workspace]
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            seen = set(data) if isinstance(data, list) else set()
        except (OSError, ValueError) as exc:
            logger.warning("Could not read %s, starting empty: %s", path, exc)
            seen = set()
        self._cache[workspace] = seen
        return seen

    async def _save(self, workspace: str, seen: set[str]) -> None:
        path = self._path_for(workspace)
        os.makedirs(path.parent, exist_ok=True)
        # Atomic write: stage to .tmp, then replace.
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(sorted(seen), ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
        self._cache[workspace] = seen
