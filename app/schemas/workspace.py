"""Schemas for workspace admin endpoints (AGENTS.MD §8)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class CreateWorkspaceRequest(BaseModel):
    name: str = Field(..., description="lowercase a-z0-9_, max 64 chars")
    display_name: str | None = None
    default_llm_model: str | None = None
    default_embedding_model: str | None = None


class WorkspaceInfo(BaseModel):
    name: str
    storage_path: str


class WorkspaceListResponse(BaseModel):
    workspaces: list[WorkspaceInfo]
