"""Factory Pattern — build a LightRAGWorkspace given a workspace name and config.

The factory does NOT instantiate raw LightRAG objects directly. Instead it
delegates to LightRAGAdapter, keeping all third-party usage behind one seam
(per AGENTS.MD §6.6 Adapter Pattern, §11 security: no direct dependency leak).
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from RAGOrchestrator.Adapters.lightrag_adapter import LightRAGAdapter
from RAGOrchestrator.LightRAGWorkspace import LightRAGWorkspace


@dataclass(frozen=True)
class LightRAGFactoryConfig:
    """Defaults used when a workspace doesn't override per-instance.

    Storage layout follows AGENTS.MD §3 — one folder per workspace, never
    a global combined store.
    """

    storage_root: str = "storage/lightrag"
    llm_model: str = "qwen2.5:7b"
    embedding_model: str = "bge-m3"
    embedding_dim: int = 1024
    ollama_host: str = "http://localhost:11434"


class LightRAGFactory:
    def __init__(self, config: LightRAGFactoryConfig | None = None) -> None:
        self._config = config or LightRAGFactoryConfig()

    async def create_workspace(
        self,
        name: str,
        *,
        llm_model: str | None = None,
        embedding_model: str | None = None,
    ) -> LightRAGWorkspace:
        # AGENTS.MD §3: each workspace MUST get its own storage path.
        working_dir = os.path.join(self._config.storage_root, name)
        os.makedirs(working_dir, exist_ok=True)

        adapter = LightRAGAdapter(
            working_dir=working_dir,
            llm_model=llm_model or self._config.llm_model,
            embedding_model=embedding_model or self._config.embedding_model,
            embedding_dim=self._config.embedding_dim,
            ollama_host=self._config.ollama_host,
        )
        await adapter.initialize()
        return LightRAGWorkspace(name=name, rag_client=adapter)


__all__ = ["LightRAGFactory", "LightRAGFactoryConfig"]
