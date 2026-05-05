"""General LLM API (AGENTS.MD §4.1).

These endpoints do NOT touch LightRAG. They proxy to Ollama after API key
+ permission checks.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.permissions import ClientPermissions, model_allowed
from app.core.security import require_client
from app.schemas.chat import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    EmbeddingRequest,
    EmbeddingResponse,
    ModelInfo,
    ModelsResponse,
)
from app.services.container import Container, get_container

router = APIRouter(prefix="/v1", tags=["llm"])


def _container() -> Container:
    return get_container()


@router.get("/models", response_model=ModelsResponse)
async def list_models(
    _: ClientPermissions = Depends(require_client),
    c: Container = Depends(_container),
) -> ModelsResponse:
    raw = await c.ollama.list_models()
    models = [
        ModelInfo(
            name=item.get("name", ""),
            size=item.get("size"),
            digest=item.get("digest"),
        )
        for item in raw
    ]
    return ModelsResponse(models=models)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    client: ClientPermissions = Depends(require_client),
    c: Container = Depends(_container),
) -> ChatResponse:
    if not model_allowed(client, request.model):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=f"Model not allowed: {request.model}")
    options = {}
    if request.temperature is not None:
        options["temperature"] = request.temperature
    if request.top_p is not None:
        options["top_p"] = request.top_p

    result = await c.ollama.chat(
        model=request.model,
        messages=[m.model_dump() for m in request.messages],
        stream=False,
        options=options or None,
    )
    msg = result.get("message", {}) or {}
    return ChatResponse(
        model=request.model,
        message=ChatMessage(role=msg.get("role", "assistant"), content=msg.get("content", "")),
        done=bool(result.get("done", True)),
    )


@router.post("/embeddings", response_model=EmbeddingResponse)
async def embeddings(
    request: EmbeddingRequest,
    client: ClientPermissions = Depends(require_client),
    c: Container = Depends(_container),
) -> EmbeddingResponse:
    if not model_allowed(client, request.model):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=f"Model not allowed: {request.model}")
    vectors = await c.ollama.embeddings(model=request.model, prompt=request.input)
    return EmbeddingResponse(model=request.model, embeddings=vectors)
