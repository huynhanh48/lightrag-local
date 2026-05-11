"""Per-caller permission model.

`ClientPermissions` is the value resolved from `x-api-key` and is what services
use to gate features. Two construction paths:

* `master_permissions()` — env-based super-admin secret (`MASTER_API_KEY`).
* `permissions_from_orm(record)` — DB-issued key row.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from app.models.api_key import ApiKey


@dataclass(frozen=True)
class ClientPermissions:
    api_key_id: uuid.UUID | None
    is_admin: bool
    can_query: bool = True
    can_upload: bool = False
    can_index: bool = False
    can_use_text: bool = True
    can_use_pdf: bool = True
    can_use_image: bool = False
    can_use_docx: bool = True
    can_use_ocr: bool = False
    allowed_workspaces: frozenset[str] = field(default_factory=frozenset)
    allowed_models: frozenset[str] = field(default_factory=frozenset)
    # Per-key default (kind, model). When set, /v1/chat & /v1/embeddings
    # fall back to these if the request omits them, and workspaces created
    # by this caller inherit them as bound (kind, model).
    default_llm_kind: str | None = None
    default_llm_model: str | None = None
    default_embedding_kind: str | None = None
    default_embedding_model: str | None = None


def master_permissions() -> ClientPermissions:
    """Resolve the env-based master key into a fully-privileged caller."""
    return ClientPermissions(
        api_key_id=None,
        is_admin=True,
        can_query=True,
        can_upload=True,
        can_index=True,
        can_use_text=True,
        can_use_pdf=True,
        can_use_image=True,
        can_use_docx=True,
        can_use_ocr=True,
        allowed_workspaces=frozenset({"*"}),
        allowed_models=frozenset({"*"}),
        default_llm_kind=None,
        default_llm_model=None,
        default_embedding_kind=None,
        default_embedding_model=None,
    )


def permissions_from_orm(record: ApiKey) -> ClientPermissions:
    if record.role == "admin":
        return ClientPermissions(
            api_key_id=record.id,
            is_admin=True,
            can_query=True,
            can_upload=True,
            can_index=True,
            can_use_text=True,
            can_use_pdf=True,
            can_use_image=True,
            can_use_docx=True,
            can_use_ocr=True,
            allowed_workspaces=frozenset(record.allowed_workspaces or []),
            allowed_models=frozenset(record.allowed_models or []),
            default_llm_kind=record.default_llm_kind,
            default_llm_model=record.default_llm_model,
            default_embedding_kind=record.default_embedding_kind,
            default_embedding_model=record.default_embedding_model,
        )
    return ClientPermissions(
        api_key_id=record.id,
        is_admin=False,
        can_query=record.can_query,
        can_upload=record.can_upload,
        can_index=record.can_index,
        can_use_text=record.can_use_text,
        can_use_pdf=record.can_use_pdf,
        can_use_image=record.can_use_image,
        can_use_docx=record.can_use_docx,
        can_use_ocr=record.can_use_ocr,
        allowed_workspaces=frozenset(record.allowed_workspaces or []),
        allowed_models=frozenset(record.allowed_models or []),
        default_llm_kind=record.default_llm_kind,
        default_llm_model=record.default_llm_model,
        default_embedding_kind=record.default_embedding_kind,
        default_embedding_model=record.default_embedding_model,
    )


def workspace_allowed(perms: ClientPermissions, workspace: str) -> bool:
    if "*" in perms.allowed_workspaces:
        return True
    return workspace in perms.allowed_workspaces


def model_allowed(perms: ClientPermissions, model: str) -> bool:
    if "*" in perms.allowed_models:
        return True
    return model in perms.allowed_models
