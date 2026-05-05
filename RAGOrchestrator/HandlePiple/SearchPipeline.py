"""Search pipeline — read-only query against a single workspace.

AGENTS.MD §5.1: search MUST NOT auto-index user-submitted files.
"""
from __future__ import annotations

from typing import Any

from RAGOrchestrator.HandlePiple import BaseRAGPipeline


class SearchPipeline(BaseRAGPipeline):
    async def run(
        self,
        workspace_name: str,
        input_type: str,
        input_data: Any,
        *,
        mode: str = "hybrid",
        return_sources: bool = True,
    ) -> dict[str, Any]:
        query_text = await self.prepare_text(input_type, input_data)
        workspace = await self.get_workspace(workspace_name)
        result = await workspace.search(query_text, mode=mode)
        return {
            "workspace": workspace_name,
            "query_text": query_text,
            "answer": result,
            "return_sources": return_sources,
        }
