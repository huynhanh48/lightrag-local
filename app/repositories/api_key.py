"""All SQL queries against the `api_keys` table."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import ApiKey


class ApiKeyRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, key_id: uuid.UUID) -> ApiKey | None:
        return await self.db.get(ApiKey, key_id)

    async def get_by_hash(self, key_hash: str) -> ApiKey | None:
        stmt = select(ApiKey).where(ApiKey.key_hash == key_hash)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list(self, *, skip: int = 0, limit: int = 100) -> list[ApiKey]:
        stmt = (
            select(ApiKey).order_by(desc(ApiKey.created_at)).offset(skip).limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, key: ApiKey) -> ApiKey:
        self.db.add(key)
        await self.db.commit()
        await self.db.refresh(key)
        return key

    async def update(self, key: ApiKey, fields: dict[str, object]) -> ApiKey:
        for column, value in fields.items():
            setattr(key, column, value)
        await self.db.commit()
        await self.db.refresh(key)
        return key

    async def revoke(self, key: ApiKey) -> ApiKey:
        key.revoked_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(key)
        return key

    async def touch_last_used(self, key: ApiKey) -> None:
        key.last_used_at = datetime.now(timezone.utc)
        await self.db.commit()
