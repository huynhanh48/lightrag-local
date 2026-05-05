"""API key authentication (AGENTS.MD §11.3).

`x-api-key` header is the single auth mechanism in MVP. The dependency
returns the resolved `ClientPermissions` so routers can do permission
checks without re-fetching.
"""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException, status

from app.core.config import Settings, get_settings
from app.core.permissions import ClientPermissions, PermissionRegistry


def _registry(settings: Settings = Depends(get_settings)) -> PermissionRegistry:
    return PermissionRegistry(settings)


async def require_client(
    x_api_key: str | None = Header(default=None, alias="x-api-key"),
    registry: PermissionRegistry = Depends(_registry),
) -> ClientPermissions:
    if not x_api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Missing x-api-key header.")
    perms = registry.get(x_api_key)
    if perms is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid API key.")
    return perms


async def require_admin(
    client: ClientPermissions = Depends(require_client),
) -> ClientPermissions:
    if not client.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin only.")
    return client
