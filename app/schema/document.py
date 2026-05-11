"""Pydantic schemas for the documents resource."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


DocumentStatus = Literal["indexed", "skipped_duplicate", "failed"]


class DocumentResponse(BaseModel):
    id: uuid.UUID
    workspace_name: str
    filename: str | None
    content_type: str | None
    object_key: str | None
    download_url: str | None = None
    input_type: str
    content_hash: str
    chars: int
    status: DocumentStatus
    error_message: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
