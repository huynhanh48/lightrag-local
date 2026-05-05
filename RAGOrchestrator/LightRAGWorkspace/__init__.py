"""Composite Pattern — LightRAGParent manages many isolated LightRAGWorkspace
children. Each workspace exposes the same RAGComponent interface.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from RAGOrchestrator.Adapters.lightrag_adapter import LightRAGAdapter


class RAGComponent(ABC):
    @abstractmethod
    async def update_document(self, content: str) -> Any:
        ...

    @abstractmethod
    async def search(self, query: str, mode: str = "hybrid") -> Any:
        ...


class LightRAGWorkspace(RAGComponent):
    """One isolated knowledge store. Wraps a single LightRAGAdapter instance."""

    def __init__(self, name: str, rag_client: LightRAGAdapter) -> None:
        self.name = name
        self._rag = rag_client

    async def update_document(self, content: str) -> Any:
        return await self._rag.insert(content)

    async def search(self, query: str, mode: str = "hybrid") -> Any:
        return await self._rag.query(query, mode=mode)


class LightRAGParent:
    """Composite root — registry of child workspaces, accessed by name."""

    def __init__(self) -> None:
        self._workspaces: dict[str, LightRAGWorkspace] = {}

    def add_workspace(self, name: str, workspace: LightRAGWorkspace) -> None:
        self._workspaces[name] = workspace

    def has_workspace(self, name: str) -> bool:
        return name in self._workspaces

    def get_workspace(self, name: str) -> LightRAGWorkspace:
        if name not in self._workspaces:
            raise KeyError(f"Workspace not found: {name!r}")
        return self._workspaces[name]

    def list_workspaces(self) -> list[str]:
        return sorted(self._workspaces.keys())


__all__ = ["RAGComponent", "LightRAGWorkspace", "LightRAGParent"]
