"""Provider status endpoint — admin-only.

Tells the operator which backend (azure / ollama) is currently configured
+ reachable, plus what the gateway-level default is. Use this before
flipping `DEFAULT_PROVIDER_KIND` or pointing an api-key default at a
backend, to confirm the switch will actually work.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.permissions import ClientPermissions
from app.core.security import require_admin
from app.schema.provider import ProvidersStatusResponse
from app.services.provider_status_service import ProviderStatusService

providerRouter = APIRouter(prefix="/admin/providers", tags=["admin"])


@providerRouter.get(
    "/status",
    response_model=ProvidersStatusResponse,
    summary="Show which backends are configured + reachable",
)
async def providers_status(
    _: ClientPermissions = Depends(require_admin),
    service: ProviderStatusService = Depends(),
) -> ProvidersStatusResponse:
    return await service.status()
