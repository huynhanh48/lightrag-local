"""Schemas for the provider status endpoint."""

from __future__ import annotations

from pydantic import BaseModel


class ProviderStatus(BaseModel):
    kind: str
    configured: bool
    healthy: bool
    error: str | None = None
    models_count: int | None = None


class ProvidersStatusResponse(BaseModel):
    default_kind: str
    providers: list[ProviderStatus]
