"""SQL access for the `workspaces` metadata table."""

from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workspace import Workspace


class WorkspaceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_name(self, name: str) -> Workspace | None:
        return await self.db.get(Workspace, name)

    async def list(self, *, skip: int = 0, limit: int = 100) -> list[Workspace]:
        stmt = (
            select(Workspace)
            .order_by(desc(Workspace.created_at))
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, workspace: Workspace) -> Workspace:
        self.db.add(workspace)
        await self.db.commit()
        await self.db.refresh(workspace)
        return workspace
