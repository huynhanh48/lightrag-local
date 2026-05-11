"""ChatService model + kind resolution: request → key default → settings default."""

from __future__ import annotations

import uuid
from typing import Any

import pytest

from app.core.permissions import ClientPermissions
from app.exception import ForbiddenException
from app.schema.chat import ChatMessage, ChatRequest, EmbeddingRequest
from app.services.chat_service import ChatService


class _StubProvider:
    name = "ollama"

    def __init__(self) -> None:
        self.last_chat_model: str | None = None
        self.last_embed_model: str | None = None

    async def list_models(self) -> list[dict[str, Any]]:
        return []

    async def chat(
        self, model: str, messages: list[dict], *, stream: bool, options: dict | None
    ) -> dict[str, Any]:
        self.last_chat_model = model
        return {"message": {"role": "assistant", "content": "ok"}, "done": True}

    async def embeddings(
        self, model: str, prompt: str | list[str]
    ) -> list[list[float]]:
        self.last_embed_model = model
        return [[0.1, 0.2, 0.3]]

    async def health(self) -> None:
        return None


class _StubSettings:
    default_provider_kind = "ollama"


def _client(
    *,
    default_llm: str | None = None,
    default_embedding: str | None = None,
    allowed: frozenset[str] = frozenset({"*"}),
) -> ClientPermissions:
    return ClientPermissions(
        api_key_id=uuid.uuid4(),
        is_admin=False,
        allowed_models=allowed,
        default_llm_model=default_llm,
        default_embedding_model=default_embedding,
    )


def _service_with(
    monkeypatch: pytest.MonkeyPatch, provider: _StubProvider
) -> ChatService:
    service = ChatService.__new__(ChatService)
    service._settings = _StubSettings()  # type: ignore[attr-defined]

    import app.services.chat_service as mod

    monkeypatch.setattr(mod, "build_provider", lambda kind, settings: provider)
    return service


@pytest.mark.asyncio
async def test_chat_uses_request_model_when_provided(monkeypatch) -> None:
    provider = _StubProvider()
    service = _service_with(monkeypatch, provider)

    request = ChatRequest(
        model="explicit-model:latest",
        messages=[ChatMessage(role="user", content="hi")],
    )
    result = await service.chat(request, _client(default_llm="fallback:latest"))

    assert result.model == "explicit-model:latest"
    assert provider.last_chat_model == "explicit-model:latest"


@pytest.mark.asyncio
async def test_chat_falls_back_to_key_default_when_model_omitted(monkeypatch) -> None:
    provider = _StubProvider()
    service = _service_with(monkeypatch, provider)

    request = ChatRequest(messages=[ChatMessage(role="user", content="hi")])
    result = await service.chat(request, _client(default_llm="fallback:latest"))

    assert result.model == "fallback:latest"
    assert provider.last_chat_model == "fallback:latest"


@pytest.mark.asyncio
async def test_chat_rejects_when_no_request_model_and_no_default(monkeypatch) -> None:
    service = _service_with(monkeypatch, _StubProvider())
    request = ChatRequest(messages=[ChatMessage(role="user", content="hi")])

    with pytest.raises(ForbiddenException):
        await service.chat(request, _client())


@pytest.mark.asyncio
async def test_embeddings_falls_back_to_key_default(monkeypatch) -> None:
    provider = _StubProvider()
    service = _service_with(monkeypatch, provider)

    request = EmbeddingRequest(input="probe")
    result = await service.embeddings(
        request, _client(default_embedding="bge-m3:latest")
    )

    assert result.model == "bge-m3:latest"
    assert provider.last_embed_model == "bge-m3:latest"


@pytest.mark.asyncio
async def test_chat_blocks_when_resolved_model_not_in_allowlist(monkeypatch) -> None:
    service = _service_with(monkeypatch, _StubProvider())
    request = ChatRequest(messages=[ChatMessage(role="user", content="hi")])
    client = _client(
        default_llm="fallback:latest",
        allowed=frozenset({"only:other"}),
    )
    with pytest.raises(ForbiddenException):
        await service.chat(request, client)
