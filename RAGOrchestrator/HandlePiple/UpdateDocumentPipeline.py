"""Update pipeline — index a document into one workspace.

AGENTS.MD §5.2 + §9: only callers with `can_index` should hit this. Permission
checks live in the FastAPI layer (app/core/permissions.py); this class is pure.

Dedup: the pipeline holds a `DocumentDedupStore`. Before calling the workspace
adapter, the cleaned text's SHA-256 is checked. If the hash is already in the
workspace's store, the insert is skipped and the response status changes to
`skipped_duplicate` so the caller can distinguish "indexed" from "already had
this content". This protects the knowledge graph from being polluted by
re-uploads of the same PDF / DOCX / image.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from RAGOrchestrator.HandlePiple import BaseRAGPipeline
from RAGOrchestrator.HandlePiple.DocumentDedupStore import (
    DocumentDedupStore,
    hash_text,
)
from RAGOrchestrator.InputProcessor import InputProcessor
from RAGOrchestrator.WorkspaceRegistry import WorkspaceRegistry

logger = logging.getLogger(__name__)


class UpdateDocumentPipeline(BaseRAGPipeline):
    def __init__(
        self,
        registry: WorkspaceRegistry,
        input_processor: InputProcessor,
        dedup_store: DocumentDedupStore | None = None,
    ) -> None:
        super().__init__(registry=registry, input_processor=input_processor)
        self._dedup = dedup_store

    async def run(
        self,
        workspace_name: str,
        input_type: str,
        input_data: Any,
        *,
        file_path: str | None = None,
    ) -> dict[str, Any]:
        label = file_path or "<noname>"
        t0 = time.perf_counter()
        logger.info(
            "[%s] stage: prepare_text (type=%s) for %s",
            workspace_name,
            input_type,
            label,
        )
        text = await self.prepare_text(input_type, input_data)
        logger.info(
            "[%s] stage: prepare_text done in %.2fs (chars=%d) for %s",
            workspace_name,
            time.perf_counter() - t0,
            len(text),
            label,
        )
        if not text.strip():
            raise ValueError("Cannot index an empty document.")

        content_hash = hash_text(text)
        if self._dedup is not None and await self._dedup.is_duplicate(
            workspace_name, content_hash
        ):
            logger.info("[%s] dedup hit, skip insert for %s", workspace_name, label)
            return {
                "workspace": workspace_name,
                "status": "skipped_duplicate",
                "chars": len(text),
                "content_hash": content_hash,
                "result": None,
            }

        workspace = await self.get_workspace(workspace_name)
        t1 = time.perf_counter()
        logger.info("[%s] stage: lightrag.ainsert start for %s", workspace_name, label)
        result = await workspace.update_document(text, file_path=file_path)
        logger.info(
            "[%s] stage: lightrag.ainsert done in %.2fs for %s",
            workspace_name,
            time.perf_counter() - t1,
            label,
        )

        if self._dedup is not None:
            await self._dedup.remember(workspace_name, content_hash)

        return {
            "workspace": workspace_name,
            "status": "indexed",
            "chars": len(text),
            "content_hash": content_hash,
            "result": result,
        }
