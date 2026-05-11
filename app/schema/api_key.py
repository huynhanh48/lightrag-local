"""Pydantic schemas for the API key admin endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ApiKeyRole = Literal["admin", "user"]
ProviderKind = Literal["azure", "ollama"]


class ApiKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    role: ApiKeyRole = "user"
    can_query: bool = True
    can_upload: bool = False
    can_index: bool = False
    can_use_text: bool = True
    can_use_pdf: bool = True
    can_use_image: bool = False
    can_use_docx: bool = True
    can_use_ocr: bool = False
    allowed_workspaces: list[str] = Field(default_factory=lambda: ["*"])
    allowed_models: list[str] = Field(default_factory=lambda: ["*"])
    # Pair of (kind, model) per role. When set, /v1/chat etc. fall back to
    # these if the request omits them, and workspaces created by this key
    # inherit them as bound.
    default_llm_kind: ProviderKind | None = None
    default_llm_model: str | None = None
    default_embedding_kind: ProviderKind | None = None
    default_embedding_model: str | None = None
    expires_at: datetime | None = None

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "ACME app prod",
                    "role": "user",
                    "can_use_image": True,
                    "can_use_ocr": True,
                    "allowed_workspaces": ["acme_main"],
                    "allowed_models": [
                        "qwen2.5:7b",
                        "bge-m3",
                    ],
                    "default_llm_kind": "ollama",
                    "default_llm_model": "qwen2.5:7b",
                    "default_embedding_kind": "ollama",
                    "default_embedding_model": "bge-m3",
                    "expires_at": "2026-12-31T23:59:59Z",
                }
            ]
        }
    )


class ApiKeyUpdate(BaseModel):
    name: str | None = None
    can_query: bool | None = None
    can_upload: bool | None = None
    can_index: bool | None = None
    can_use_text: bool | None = None
    can_use_pdf: bool | None = None
    can_use_image: bool | None = None
    can_use_docx: bool | None = None
    can_use_ocr: bool | None = None
    allowed_workspaces: list[str] | None = None
    allowed_models: list[str] | None = None
    default_llm_kind: ProviderKind | None = None
    default_llm_model: str | None = None
    default_embedding_kind: ProviderKind | None = None
    default_embedding_model: str | None = None
    expires_at: datetime | None = None


class ApiKeyResponse(BaseModel):
    id: uuid.UUID
    name: str
    key_prefix: str
    role: ApiKeyRole
    can_query: bool
    can_upload: bool
    can_index: bool
    can_use_text: bool
    can_use_pdf: bool
    can_use_image: bool
    can_use_docx: bool
    can_use_ocr: bool
    allowed_workspaces: list[str]
    allowed_models: list[str]
    default_llm_kind: str | None
    default_llm_model: str | None
    default_embedding_kind: str | None
    default_embedding_model: str | None
    expires_at: datetime | None
    created_at: datetime
    created_by: uuid.UUID | None
    revoked_at: datetime | None
    last_used_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class ApiKeyCreatedResponse(ApiKeyResponse):
    """Returned ONCE on creation. `raw_key` cannot be recovered after this."""

    raw_key: str


class ApiKeyListResponse(BaseModel):
    items: list[ApiKeyResponse]
