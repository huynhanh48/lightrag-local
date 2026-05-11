"""ORM model for workspace metadata.

The `workspaces` table tracks which (provider kind, model) the workspace
was *created* with. Once a row exists, those values are the workspace's
binding for ingestion and embedding storage — embedding model especially
cannot change without invalidating the existing pgvector data (different
vector spaces).

Search-time LLM override is allowed (see SearchPipeline + LightRAGAdapter)
because LightRAG's `QueryParam.model_func` swaps the LLM per call without
touching the vector store.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Workspace(Base):
    __tablename__ = "workspaces"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    bound_llm_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    bound_llm_model: Mapped[str] = mapped_column(String(255), nullable=False)
    bound_embedding_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    bound_embedding_model: Mapped[str] = mapped_column(String(255), nullable=False)
    embedding_dim: Mapped[int] = mapped_column(Integer, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_by_api_key_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("api_keys.id", ondelete="SET NULL"),
        nullable=True,
    )
