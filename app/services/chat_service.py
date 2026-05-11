"""LLM proxy service — routes /v1/chat & /v1/embeddings to Azure or Ollama
based on the request's `kind` (or the API key's default, or the global
Settings default).
"""

from __future__ import annotations

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.permissions import ClientPermissions, model_allowed
from app.exception import ForbiddenException
from app.schema.chat import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    EmbeddingRequest,
    EmbeddingResponse,
    ModelInfo,
    ModelsResponse,
)
from RAGOrchestrator.Adapters.providers import (
    KNOWN_KINDS,
    ChatProvider,
    build_provider,
)


class ChatService:
    def __init__(
        self,
        settings: Settings = Depends(get_settings),
    ) -> None:
        self._settings = settings

    async def list_models(self) -> ModelsResponse:
        """Aggregate models across both backends.

        Each entry is namespaced as `<kind>/<model_id>` so callers can tell
        Azure deployments apart from Ollama tags.
        """
        models: list[ModelInfo] = []
        for kind in KNOWN_KINDS:
            try:
                provider = build_provider(kind, self._settings)
                items = await provider.list_models()
            except Exception:
                # A misconfigured backend shouldn't break the whole list.
                continue
            for item in items:
                models.append(
                    ModelInfo(
                        name=f"{kind}/{item.get('name', '')}",
                        size=item.get("size"),
                        digest=item.get("digest"),
                    )
                )
        return ModelsResponse(models=models)

    @staticmethod
    def _resolve(requested: str | None, fallback: str | None, kind: str) -> str:
        out = requested or fallback
        if not out:
            raise ForbiddenException(
                f"No {kind}: request omitted it and the API key has no "
                f"default_{kind.lower()} set."
            )
        return out

    def _resolve_provider(
        self,
        request_kind: str | None,
        client_kind: str | None,
    ) -> ChatProvider:
        kind = request_kind or client_kind or self._settings.default_provider_kind
        return build_provider(kind, self._settings)

    async def chat(
        self, request: ChatRequest, client: ClientPermissions
    ) -> ChatResponse:
        model = self._resolve(request.model, client.default_llm_model, "LLM model")
        if not model_allowed(client, model):
            raise ForbiddenException(f"Model not allowed: {model}")
        provider = self._resolve_provider(request.kind, client.default_llm_kind)

        options: dict[str, float] = {}
        if request.temperature is not None:
            options["temperature"] = request.temperature
        if request.top_p is not None:
            options["top_p"] = request.top_p

        result = await provider.chat(
            model=model,
            messages=[m.model_dump() for m in request.messages],
            stream=False,
            options=options or None,
        )
        msg = result.get("message", {}) or {}
        return ChatResponse(
            model=model,
            message=ChatMessage(
                role=msg.get("role", "assistant"),
                content=msg.get("content", ""),
            ),
            done=bool(result.get("done", True)),
        )

    async def embeddings(
        self, request: EmbeddingRequest, client: ClientPermissions
    ) -> EmbeddingResponse:
        model = self._resolve(
            request.model, client.default_embedding_model, "embedding model"
        )
        if not model_allowed(client, model):
            raise ForbiddenException(f"Model not allowed: {model}")
        provider = self._resolve_provider(request.kind, client.default_embedding_kind)
        vectors = await provider.embeddings(model=model, prompt=request.input)
        return EmbeddingResponse(model=model, embeddings=vectors)
