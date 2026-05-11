"""Provider status — probe Azure & Ollama via the factory and report which
backend is configured + reachable. Used by the admin UI / CLI to verify a
switch before bumping `DEFAULT_PROVIDER_KIND` or any caller's default.
"""

from __future__ import annotations

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.exception import BadRequestException
from app.schema.provider import ProvidersStatusResponse, ProviderStatus
from RAGOrchestrator.Adapters.providers import KNOWN_KINDS, build_provider


class ProviderStatusService:
    def __init__(self, settings: Settings = Depends(get_settings)) -> None:
        self._settings = settings

    async def status(self) -> ProvidersStatusResponse:
        items: list[ProviderStatus] = []
        for kind in KNOWN_KINDS:
            items.append(await self._probe_one(kind))
        return ProvidersStatusResponse(
            default_kind=self._settings.default_provider_kind,
            providers=items,
        )

    async def _probe_one(self, kind: str) -> ProviderStatus:
        try:
            provider = build_provider(kind, self._settings)
        except BadRequestException as exc:
            return ProviderStatus(
                kind=kind, configured=False, healthy=False, error=str(exc)
            )
        try:
            models = await provider.list_models()
        except Exception as exc:
            return ProviderStatus(
                kind=kind, configured=True, healthy=False, error=str(exc)
            )
        return ProviderStatus(
            kind=kind, configured=True, healthy=True, models_count=len(models)
        )
