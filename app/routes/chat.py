"""General LLM API: proxies to Azure or Ollama after API key + permission checks."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.permissions import ClientPermissions
from app.core.security import require_client
from app.schema.chat import (
    ChatRequest,
    ChatResponse,
    EmbeddingRequest,
    EmbeddingResponse,
    ModelsResponse,
)
from app.services.chat_service import ChatService

chatRouter = APIRouter(prefix="/v1", tags=["llm"])


@chatRouter.get(
    "/models",
    response_model=ModelsResponse,
    summary="List available models across configured backends",
)
async def list_models(
    _: ClientPermissions = Depends(require_client),
    service: ChatService = Depends(),
) -> ModelsResponse:
    return await service.list_models()


@chatRouter.post(
    "/chat",
    response_model=ChatResponse,
    summary="Run a non-streaming chat completion",
)
async def chat(
    request: ChatRequest,
    client: ClientPermissions = Depends(require_client),
    service: ChatService = Depends(),
) -> ChatResponse:
    return await service.chat(request, client)


@chatRouter.post(
    "/embeddings",
    response_model=EmbeddingResponse,
    summary="Compute text embeddings",
)
async def embeddings(
    request: EmbeddingRequest,
    client: ClientPermissions = Depends(require_client),
    service: ChatService = Depends(),
) -> EmbeddingResponse:
    return await service.embeddings(request, client)
