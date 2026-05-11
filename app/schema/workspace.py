"""Schemas for workspace admin endpoints (AGENTS.MD §8)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProviderKind = Literal["azure", "ollama"]


class CreateWorkspaceRequest(BaseModel):
    name: str = Field(..., description="lowercase a-z0-9_, max 64 chars")
    display_name: str | None = None
    # Optional overrides — when None, the API key's defaults are used (or the
    # global Settings defaults if the key has none set). The pair (LLM kind,
    # LLM model) and (embedding kind, embedding model) is "burned in" at
    # creation time and cannot be changed later for the same workspace
    # because pgvector columns are dimension-bound.
    llm_kind: ProviderKind | None = None
    llm_model: str | None = None
    embedding_kind: ProviderKind | None = None
    embedding_model: str | None = None


class WorkspaceInfo(BaseModel):
    name: str
    storage_path: str
    bound_llm_kind: str | None = None
    bound_llm_model: str | None = None
    bound_embedding_kind: str | None = None
    bound_embedding_model: str | None = None
    embedding_dim: int | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class WorkspaceListResponse(BaseModel):
    workspaces: list[WorkspaceInfo]
