"""Schemas for the General LLM API (AGENTS.MD §4.1)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    model: str = Field(..., description="Ollama model name, e.g. qwen2.5:7b")
    messages: list[ChatMessage] = Field(..., min_length=1)
    stream: bool = False
    temperature: float | None = None
    top_p: float | None = None


class ChatResponse(BaseModel):
    model: str
    message: ChatMessage
    done: bool = True


class EmbeddingRequest(BaseModel):
    model: str
    input: str | list[str]


class EmbeddingResponse(BaseModel):
    model: str
    embeddings: list[list[float]]


class ModelInfo(BaseModel):
    name: str
    size: int | None = None
    digest: str | None = None


class ModelsResponse(BaseModel):
    models: list[ModelInfo]
