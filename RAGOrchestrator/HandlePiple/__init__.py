"""Template Method Pattern — common base for Search and Update pipelines.

Each pipeline:
  1. Resolves a workspace via the registry (AGENTS.MD §3 isolation).
  2. Converts text/pdf/image/docx input to plain text via InputProcessor.
  3. Normalizes the extracted text (Vietnamese-aware) before search/index so
     all downstream RAG operations work on canonical NFC text.
  4. Runs its specialized step (search vs index).
"""

from __future__ import annotations

from typing import Any

from RAGOrchestrator.InputProcessor import InputProcessor
from RAGOrchestrator.LightRAGWorkspace import LightRAGWorkspace
from RAGOrchestrator.WorkspaceRegistry import WorkspaceRegistry
from app.utils.text_cleaner import clean_text


class BaseRAGPipeline:
    def __init__(
        self, registry: WorkspaceRegistry, input_processor: InputProcessor
    ) -> None:
        self._registry = registry
        self._input_processor = input_processor

    async def prepare_text(self, input_type: str, input_data: Any) -> str:
        raw = await self._input_processor.extract(input_type, input_data)
        return clean_text(raw)

    async def get_workspace(self, workspace_name: str) -> LightRAGWorkspace:
        cached = self._registry.get_cached(workspace_name)
        if cached is None:
            raise ValueError(
                f"Workspace {workspace_name!r} has not been loaded. "
                "The service layer must call WorkspaceService.ensure_loaded() "
                "before invoking a pipeline."
            )
        return cached


__all__ = ["BaseRAGPipeline"]
