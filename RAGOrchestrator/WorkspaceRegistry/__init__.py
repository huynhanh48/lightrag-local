"""Registry Pattern — async-safe cache of LightRAGWorkspace instances.

Goal (AGENTS.MD §6.4): never instantiate the same LightRAG twice; serve
existing workspaces fast; create new ones on demand from the factory.

Each new workspace must be created with a (LLM provider, LLM model,
embedding provider, embedding model) tuple — those four bind the
LightRAG instance for its lifetime. The DB-side `workspaces` row is the
source of truth across restarts; this registry is just the in-process
cache.
"""

from __future__ import annotations

import asyncio

from RAGOrchestrator.Adapters.providers import ChatProvider
from RAGOrchestrator.LightRAGFactory import LightRAGFactory
from RAGOrchestrator.LightRAGWorkspace import LightRAGParent, LightRAGWorkspace


class WorkspaceRegistry:
    def __init__(self, factory: LightRAGFactory, parent: LightRAGParent) -> None:
        self._factory = factory
        self._parent = parent
        self._lock = asyncio.Lock()

    async def get_or_create(
        self,
        name: str,
        *,
        llm_provider: ChatProvider,
        llm_model: str,
        embedding_provider: ChatProvider,
        embedding_model: str,
        embedding_dim: int | None = None,
    ) -> LightRAGWorkspace:
        if self._parent.has_workspace(name):
            return self._parent.get_workspace(name)

        async with self._lock:
            if self._parent.has_workspace(name):
                return self._parent.get_workspace(name)
            workspace = await self._factory.create_workspace(
                name,
                llm_provider=llm_provider,
                llm_model=llm_model,
                embedding_provider=embedding_provider,
                embedding_model=embedding_model,
                embedding_dim=embedding_dim,
            )
            self._parent.add_workspace(name, workspace)
            return workspace

    def get_cached(self, name: str) -> LightRAGWorkspace | None:
        if self._parent.has_workspace(name):
            return self._parent.get_workspace(name)
        return None

    def list(self) -> list[str]:
        return self._parent.list_workspaces()

    def evict(self, name: str) -> None:
        self._parent.remove_workspace(name)


__all__ = ["WorkspaceRegistry"]
