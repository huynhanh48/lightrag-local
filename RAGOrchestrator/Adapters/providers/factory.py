"""Provider factory — pick Azure or Ollama from a `kind` string + `Settings`.

The project supports exactly two backends. Configuration for both lives in
env vars (loaded into `Settings`) — there is no per-row DB config. To add
a third backend later, add a new module + a new branch here.
"""

from __future__ import annotations

from typing import Literal

from app.core.config import Settings
from app.exception import BadRequestException
from RAGOrchestrator.Adapters.providers.azure_openai import AzureOpenAIProvider
from RAGOrchestrator.Adapters.providers.base import ChatProvider
from RAGOrchestrator.Adapters.providers.ollama import OllamaProvider

ProviderKind = Literal["azure", "ollama"]
KNOWN_KINDS: tuple[ProviderKind, ...] = ("azure", "ollama")


def build_provider(kind: str, settings: Settings) -> ChatProvider:
    if kind == "azure":
        return _build_azure(settings)
    if kind == "ollama":
        return _build_ollama(settings)
    raise BadRequestException(
        f"Unknown provider kind {kind!r}. Known: {', '.join(KNOWN_KINDS)}."
    )


def _build_azure(settings: Settings) -> AzureOpenAIProvider:
    if not settings.azure_openai_endpoint:
        raise BadRequestException(
            "Azure provider requested but AZURE_OPENAI_ENDPOINT is unset."
        )
    if not settings.azure_openai_api_key:
        raise BadRequestException(
            "Azure provider requested but AZURE_OPENAI_API_KEY is unset."
        )
    return AzureOpenAIProvider(
        endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
        api_key=settings.azure_openai_api_key,
        timeout=settings.azure_openai_timeout_seconds,
    )


def _build_ollama(settings: Settings) -> OllamaProvider:
    return OllamaProvider(
        host=settings.ollama_host,
        timeout=settings.ollama_timeout_seconds,
    )
