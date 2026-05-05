"""Update pipeline — index a document into one workspace.

AGENTS.MD §5.2 + §9: only callers with `can_index` should hit this. Permission
checks live in the FastAPI layer (app/core/permissions.py); this class is pure.
"""
from __future__ import annotations

from typing import Any

from RAGOrchestrator.HandlePiple import BaseRAGPipeline


class UpdateDocumentPipeline(BaseRAGPipeline):
    async def run(
        self,
        workspace_name: str,
        input_type: str,
        input_data: Any,
    ) -> dict[str, Any]:
        text = await self.prepare_text(input_type, input_data)
        if not text.strip():
            raise ValueError("Cannot index an empty document.")
        workspace = await self.get_workspace(workspace_name)
        result = await workspace.update_document(text)
        return {
            "workspace": workspace_name,
            "status": "indexed",
            "chars": len(text),
            "result": result,
        }
