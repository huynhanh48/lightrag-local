"""ORM model for gateway-issued API keys.

Hashed at rest (SHA-256). The raw key is shown to the caller exactly once at
creation time and is never persisted in plaintext.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)

    can_query: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_upload: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_index: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_use_text: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_use_pdf: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_use_image: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_use_docx: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_use_ocr: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    allowed_workspaces: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    allowed_models: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )

    # Per-key (kind, model) defaults — when set, /v1/chat & /v1/embeddings
    # fall back to these if the request omits `kind`/`model`. Workspaces
    # created by this key inherit them as `bound_*`.
    default_llm_kind: Mapped[str | None] = mapped_column(String(16), nullable=True)
    default_llm_model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    default_embedding_kind: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )
    default_embedding_model: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("api_keys.id", ondelete="SET NULL"),
        nullable=True,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
