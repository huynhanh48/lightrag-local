"""Template Method Pattern — common base for Search and Update pipelines.

Each pipeline:
  1. Resolves a workspace via the registry (AGENTS.MD §3 isolation).
  2. Converts text/pdf/image input to plain text via InputProcessor.
  3. Runs its specialized step (search vs index).
"""
from __future__ import annotations

from typing import Any

from RAGOrchestrator.InputProcessor import InputProcessor
from RAGOrchestrator.LightRAGWorkspace import LightRAGWorkspace
from RAGOrchestrator.WorkspaceRegistry import WorkspaceRegistry


class BaseRAGPipeline:
    def __init__(self, registry: WorkspaceRegistry, input_processor: InputProcessor) -> None:
        self._registry = registry
        self._input_processor = input_processor

    async def prepare_text(self, input_type: str, input_data: Any) -> str:
        return await self._input_processor.extract(input_type, input_data)

    async def get_workspace(self, workspace_name: str) -> LightRAGWorkspace:
        return await self._registry.get_or_create(workspace_name)


__all__ = ["BaseRAGPipeline"]
