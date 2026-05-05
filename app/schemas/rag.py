"""Schemas for RAG endpoints (AGENTS.MD §10)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class SearchTextRequest(BaseModel):
    input_type: Literal["text"] = "text"
    text: str = Field(..., min_length=1)
    mode: Literal["naive", "local", "global", "hybrid"] = "hybrid"
    return_sources: bool = True


class SearchResponse(BaseModel):
    workspace: str
    query_text: str
    answer: Any
    return_sources: bool = True


class IndexResponse(BaseModel):
    workspace: str
    status: Literal["indexed"]
    chars: int
    result: Any | None = None
