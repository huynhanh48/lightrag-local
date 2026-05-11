"""x-api-key authentication.

Resolution order:
  1. Constant-time compare against `MASTER_API_KEY` env (super-admin).
  2. SHA-256 lookup in the `api_keys` DB table; reject if revoked / expired.
"""

from __future__ import annotations

import hmac
import logging
from datetime import datetime, timezone

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.permissions import (
    ClientPermissions,
    master_permissions,
    permissions_from_orm,
)
from app.db.database import get_db
from app.exception import ForbiddenException, UnauthorizedException
from app.lib.api_key import hash_key
from app.repositories.api_key import ApiKeyRepository

logger = logging.getLogger(__name__)


async def require_client(
    x_api_key: str | None = Header(default=None, alias="x-api-key"),
    settings: Settings = Depends(get_settings),
    db: AsyncSession = Depends(get_db),
) -> ClientPermissions:
    if not x_api_key:
        raise UnauthorizedException("Missing x-api-key header.")

    if hmac.compare_digest(x_api_key, settings.master_api_key):
        return master_permissions()

    repo = ApiKeyRepository(db=db)
    record = await repo.get_by_hash(hash_key(x_api_key))
    if record is None:
        raise UnauthorizedException("Invalid API key.")
    if record.revoked_at is not None:
        raise UnauthorizedException("API key revoked.")
    if record.expires_at is not None and record.expires_at <= datetime.now(
        timezone.utc
    ):
        raise UnauthorizedException("API key expired.")

    record.last_used_at = datetime.now(timezone.utc)
    await db.commit()

    return permissions_from_orm(record)


async def require_admin(
    client: ClientPermissions = Depends(require_client),
) -> ClientPermissions:
    if not client.is_admin:
        raise ForbiddenException("Admin only.")
    return client


async def require_master(
    x_api_key: str | None = Header(default=None, alias="x-api-key"),
    settings: Settings = Depends(get_settings),
) -> ClientPermissions:
    """Master key only. Used for break-glass operations (revoke, mint admins)."""
    if not x_api_key:
        raise UnauthorizedException("Missing x-api-key header.")
    if not hmac.compare_digest(x_api_key, settings.master_api_key):
        raise ForbiddenException("Master key required.")
    return master_permissions()


def is_master_caller(client: ClientPermissions) -> bool:
    """Master key has no DB id; admin DB-keys do."""
    return client.is_admin and client.api_key_id is None
