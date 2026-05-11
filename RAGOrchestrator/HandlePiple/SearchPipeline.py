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
        llm_provider_override: Any = None,
        llm_model_override: str | None = None,
    ) -> dict[str, Any]:
        query_text = await self.prepare_text(input_type, input_data)
        if not query_text.strip():
            raise ValueError(
                "Could not extract any text from the input. "
                "If this is a scanned document, ensure OCR is enabled."
            )
        workspace = self._registry.get_cached(workspace_name)
        if workspace is None:
            raise ValueError(
                f"Workspace {workspace_name!r} has not been initialised. "
                f"Create it first via POST /admin/workspaces."
            )
        result = await workspace.search(
            query_text,
            mode=mode,
            llm_provider_override=llm_provider_override,
            llm_model_override=llm_model_override,
        )
        return {
            "workspace": workspace_name,
            "query_text": query_text,
            "answer": result,
            "return_sources": return_sources,
        }
