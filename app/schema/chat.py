"""Schemas for the General LLM API (AGENTS.MD §4.1)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ProviderKind = Literal["azure", "ollama"]


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    # Optional — when omitted, the API key's `default_llm_kind` (or the
    # global Settings default) is used.
    kind: ProviderKind | None = Field(
        None,
        description="Backend to call. One of 'azure', 'ollama'.",
    )
    # Optional — when omitted, the API key's `default_llm_model` is used.
    model: str | None = Field(
        None,
        description=(
            "Model / deployment name within the resolved provider. "
            "Omit to use the API key's default_llm_model."
        ),
    )
    messages: list[ChatMessage] = Field(..., min_length=1)
    stream: bool = False
    temperature: float | None = None
    top_p: float | None = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "kind": "azure",
                    "model": "gpt-4o",
                    "messages": [{"role": "user", "content": "Xin chào, bạn là ai?"}],
                    "stream": False,
                }
            ]
        }
    }


class ChatResponse(BaseModel):
    model: str
    message: ChatMessage
    done: bool = True


class EmbeddingRequest(BaseModel):
    kind: ProviderKind | None = Field(
        None,
        description="Backend to call. One of 'azure', 'ollama'.",
    )
    # Optional — when omitted, the API key's `default_embedding_model` is used.
    model: str | None = None
    input: str | list[str]

    model_config = {"json_schema_extra": {"examples": [{"input": "Câu cần embed"}]}}


class EmbeddingResponse(BaseModel):
    model: str
    embeddings: list[list[float]]


class ModelInfo(BaseModel):
    name: str
    size: int | None = None
    digest: str | None = None


class ModelsResponse(BaseModel):
    models: list[ModelInfo]
