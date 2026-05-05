"""Registry Pattern — async-safe cache of LightRAGWorkspace instances.

Goal (AGENTS.MD §6.4): never instantiate the same LightRAG twice; serve
existing workspaces fast; create new ones on demand from the factory.
"""
from __future__ import annotations

import asyncio

from RAGOrchestrator.LightRAGFactory import LightRAGFactory
from RAGOrchestrator.LightRAGWorkspace import LightRAGParent, LightRAGWorkspace


class WorkspaceRegistry:
    def __init__(self, factory: LightRAGFactory, parent: LightRAGParent) -> None:
        self._factory = factory
        self._parent = parent
        self._lock = asyncio.Lock()

    async def get_or_create(self, name: str) -> LightRAGWorkspace:
        if self._parent.has_workspace(name):
            return self._parent.get_workspace(name)

        async with self._lock:
            # Re-check inside the lock to avoid duplicate construction.
            if self._parent.has_workspace(name):
                return self._parent.get_workspace(name)
            workspace = await self._factory.create_workspace(name)
            self._parent.add_workspace(name, workspace)
            return workspace

    def list(self) -> list[str]:
        return self._parent.list_workspaces()


__all__ = ["WorkspaceRegistry"]
