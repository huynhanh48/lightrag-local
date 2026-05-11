"""Admin endpoints for managing gateway-issued API keys.

Authorization model:
* Read & list & PATCH & create-user-key  → admin DB-key OR master.
* Create admin-role key                   → master only (enforced in service).
* DELETE / revoke                          → master only (enforced at route).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.core.permissions import ClientPermissions
from app.core.security import is_master_caller, require_admin, require_master
from app.schema.api_key import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyListResponse,
    ApiKeyResponse,
    ApiKeyUpdate,
)
from app.services.api_key_service import ApiKeyService

apiKeyRouter = APIRouter(prefix="/admin/api-keys", tags=["api-keys"])


@apiKeyRouter.post(
    "",
    response_model=ApiKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an API key (raw key returned only once)",
)
async def create_api_key(
    request: ApiKeyCreate,
    caller: ClientPermissions = Depends(require_admin),
    service: ApiKeyService = Depends(),
) -> ApiKeyCreatedResponse:
    return await service.create(
        request,
        is_master=is_master_caller(caller),
        created_by=caller.api_key_id,
    )


@apiKeyRouter.get(
    "",
    response_model=ApiKeyListResponse,
    summary="List API keys",
)
async def list_api_keys(
    _: ClientPermissions = Depends(require_admin),
    service: ApiKeyService = Depends(),
) -> ApiKeyListResponse:
    return await service.list()


@apiKeyRouter.get(
    "/{key_id}",
    response_model=ApiKeyResponse,
    summary="Get one API key by id",
)
async def get_api_key(
    key_id: uuid.UUID,
    _: ClientPermissions = Depends(require_admin),
    service: ApiKeyService = Depends(),
) -> ApiKeyResponse:
    return await service.get(key_id)


@apiKeyRouter.patch(
    "/{key_id}",
    response_model=ApiKeyResponse,
    summary="Update permissions or expiry",
)
async def update_api_key(
    key_id: uuid.UUID,
    request: ApiKeyUpdate,
    _: ClientPermissions = Depends(require_admin),
    service: ApiKeyService = Depends(),
) -> ApiKeyResponse:
    return await service.update(key_id, request)


@apiKeyRouter.delete(
    "/{key_id}",
    response_model=ApiKeyResponse,
    summary="Revoke an API key (master key only)",
)
async def revoke_api_key(
    key_id: uuid.UUID,
    _: ClientPermissions = Depends(require_master),
    service: ApiKeyService = Depends(),
) -> ApiKeyResponse:
    return await service.revoke(key_id)
