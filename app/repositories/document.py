"""SQL access for the `documents` metadata table."""

from __future__ import annotations

from sqlalchemy import delete, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document


class DocumentRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, document: Document) -> Document:
        self.db.add(document)
        await self.db.commit()
        await self.db.refresh(document)
        return document

    async def list_for_workspace(
        self, workspace_name: str, *, skip: int = 0, limit: int = 200
    ) -> list[Document]:
        stmt = (
            select(Document)
            .where(Document.workspace_name == workspace_name)
            .order_by(desc(Document.created_at))
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def delete_for_workspace(self, workspace_name: str) -> int:
        stmt = delete(Document).where(Document.workspace_name == workspace_name)
        result = await self.db.execute(stmt)
        await self.db.commit()
        return result.rowcount or 0
