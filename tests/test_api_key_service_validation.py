"""ApiKeyService default-pair validation against the (kind, model) factory.

The validator must reject defaults that:
* don't have BOTH `kind` and `model` set together
* point to a kind that fails to build (e.g. azure with no env)
* don't appear in the resolved provider's `list_models()`
* aren't in the api key's `allowed_models` list
"""

from __future__ import annotations

from typing import Any

import pytest

from app.exception import BadRequestException
from app.services.api_key_service import ApiKeyService


class _StubProvider:
    def __init__(self, models: list[str]) -> None:
        self._models = models

    async def list_models(self) -> list[dict[str, Any]]:
        return [{"name": m} for m in self._models]


class _StubSettings:
    default_provider_kind = "ollama"


def _service(monkeypatch: pytest.MonkeyPatch, provider: _StubProvider) -> ApiKeyService:
    service = ApiKeyService.__new__(ApiKeyService)
    service._settings = _StubSettings()  # type: ignore[attr-defined]

    import app.services.api_key_service as mod

    monkeypatch.setattr(mod, "build_provider", lambda kind, settings: provider)
    return service


@pytest.mark.asyncio
async def test_pair_must_be_both_or_neither(monkeypatch) -> None:
    service = _service(monkeypatch, _StubProvider([]))
    with pytest.raises(BadRequestException) as exc:
        await service._validate_kind_model_pair(
            kind="azure",
            model=None,
            allowed_models=["*"],
            role="LLM",
        )
    assert "must both be set" in str(exc.value)


@pytest.mark.asyncio
async def test_rejects_model_not_in_allowlist(monkeypatch) -> None:
    service = _service(monkeypatch, _StubProvider(["gpt-4o", "gpt-4o-mini"]))
    with pytest.raises(BadRequestException) as exc:
        await service._validate_kind_model_pair(
            kind="azure",
            model="gpt-4o",
            allowed_models=["azure/something-else"],
            role="LLM",
        )
    assert "allowed_models" in str(exc.value)


@pytest.mark.asyncio
async def test_rejects_model_not_in_provider(monkeypatch) -> None:
    service = _service(monkeypatch, _StubProvider(["gpt-4o-mini"]))
    with pytest.raises(BadRequestException) as exc:
        await service._validate_kind_model_pair(
            kind="azure",
            model="gpt-4o",
            allowed_models=["*"],
            role="LLM",
        )
    assert "not found on" in str(exc.value)


@pytest.mark.asyncio
async def test_passes_when_pair_valid_and_in_allowlist(monkeypatch) -> None:
    service = _service(monkeypatch, _StubProvider(["gpt-4o-mini"]))
    await service._validate_kind_model_pair(
        kind="azure",
        model="gpt-4o-mini",
        allowed_models=["azure/gpt-4o-mini"],
        role="LLM",
    )


@pytest.mark.asyncio
async def test_none_pair_skips_validation(monkeypatch) -> None:
    service = _service(monkeypatch, _StubProvider([]))
    await service._validate_kind_model_pair(
        kind=None, model=None, allowed_models=[], role="LLM"
    )
