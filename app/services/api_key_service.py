"""Lifecycle for gateway-issued API keys."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.database import get_db
from app.exception import BadRequestException, ForbiddenException, NotFoundException
from app.lib.api_key import generate_raw_key, hash_key, prefix_of
from app.models.api_key import ApiKey
from app.repositories.api_key import ApiKeyRepository
from app.schema.api_key import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyListResponse,
    ApiKeyResponse,
    ApiKeyUpdate,
)
from RAGOrchestrator.Adapters.providers import build_provider

_ADMIN_FORCED_FLAGS: dict[str, bool] = {
    "can_query": True,
    "can_upload": True,
    "can_index": True,
    "can_use_text": True,
    "can_use_pdf": True,
    "can_use_image": True,
    "can_use_docx": True,
    "can_use_ocr": True,
}


def _ensure_future(when: datetime | None) -> None:
    if when is None:
        return
    if when <= datetime.now(timezone.utc):
        raise BadRequestException("expires_at must be in the future.")


def _model_in_allowlist(kind: str, model: str, allowed: list[str]) -> bool:
    """Allowlist entries are namespaced as `<kind>/<model>` so the same
    model name on different backends can be distinguished."""
    if "*" in allowed:
        return True
    return f"{kind}/{model}" in allowed or model in allowed


class ApiKeyService:
    def __init__(
        self,
        db: AsyncSession = Depends(get_db),
        settings: Settings = Depends(get_settings),
    ) -> None:
        self.db = db
        self._settings = settings
        self.repo = ApiKeyRepository(db=db)

    async def _validate_kind_model_pair(
        self,
        *,
        kind: str | None,
        model: str | None,
        allowed_models: list[str],
        role: str,
    ) -> None:
        if kind is None and model is None:
            return
        if kind is None or model is None:
            raise BadRequestException(
                f"default_{role.lower()}_kind and default_{role.lower()}_model "
                "must both be set, or both null."
            )
        if not _model_in_allowlist(kind, model, allowed_models):
            raise BadRequestException(
                f"default_{role.lower()}_model {kind}/{model!r} is not in "
                "allowed_models."
            )
        try:
            provider = build_provider(kind, self._settings)
            available = await provider.list_models()
        except BadRequestException:
            raise
        except Exception as exc:
            raise BadRequestException(
                f"Cannot validate {role} model: {kind} backend unreachable ({exc})."
            ) from exc
        names = {item.get("name", "") for item in available}
        if model not in names:
            raise BadRequestException(f"Model {model!r} not found on {kind} backend.")

    async def create(
        self,
        request: ApiKeyCreate,
        *,
        is_master: bool,
        created_by: uuid.UUID | None,
    ) -> ApiKeyCreatedResponse:
        if request.role == "admin" and not is_master:
            raise ForbiddenException(
                "Only the master key can create admin-role API keys."
            )
        _ensure_future(request.expires_at)
        await self._validate_kind_model_pair(
            kind=request.default_llm_kind,
            model=request.default_llm_model,
            allowed_models=request.allowed_models,
            role="LLM",
        )
        await self._validate_kind_model_pair(
            kind=request.default_embedding_kind,
            model=request.default_embedding_model,
            allowed_models=request.allowed_models,
            role="embedding",
        )

        raw = generate_raw_key()
        flags = (
            _ADMIN_FORCED_FLAGS
            if request.role == "admin"
            else {
                "can_query": request.can_query,
                "can_upload": request.can_upload,
                "can_index": request.can_index,
                "can_use_text": request.can_use_text,
                "can_use_pdf": request.can_use_pdf,
                "can_use_image": request.can_use_image,
                "can_use_docx": request.can_use_docx,
                "can_use_ocr": request.can_use_ocr,
            }
        )
        record = ApiKey(
            name=request.name,
            key_prefix=prefix_of(raw),
            key_hash=hash_key(raw),
            role=request.role,
            **flags,
            allowed_workspaces=request.allowed_workspaces,
            allowed_models=request.allowed_models,
            default_llm_kind=request.default_llm_kind,
            default_llm_model=request.default_llm_model,
            default_embedding_kind=request.default_embedding_kind,
            default_embedding_model=request.default_embedding_model,
            expires_at=request.expires_at,
            created_by=created_by,
        )
        record = await self.repo.create(record)
        base = ApiKeyResponse.model_validate(record).model_dump()
        return ApiKeyCreatedResponse(**base, raw_key=raw)

    async def list(self) -> ApiKeyListResponse:
        records = await self.repo.list()
        return ApiKeyListResponse(
            items=[ApiKeyResponse.model_validate(r) for r in records]
        )

    async def get(self, key_id: uuid.UUID) -> ApiKeyResponse:
        record = await self.repo.get_by_id(key_id)
        if record is None:
            raise NotFoundException("ApiKey not found")
        return ApiKeyResponse.model_validate(record)

    async def update(self, key_id: uuid.UUID, request: ApiKeyUpdate) -> ApiKeyResponse:
        record = await self.repo.get_by_id(key_id)
        if record is None:
            raise NotFoundException("ApiKey not found")
        fields = request.model_dump(exclude_unset=True)
        if "expires_at" in fields:
            _ensure_future(fields["expires_at"])
        effective_allowed = fields.get("allowed_models") or list(
            record.allowed_models or []
        )
        if "default_llm_kind" in fields or "default_llm_model" in fields:
            await self._validate_kind_model_pair(
                kind=fields.get("default_llm_kind", record.default_llm_kind),
                model=fields.get("default_llm_model", record.default_llm_model),
                allowed_models=effective_allowed,
                role="LLM",
            )
        if "default_embedding_kind" in fields or "default_embedding_model" in fields:
            await self._validate_kind_model_pair(
                kind=fields.get(
                    "default_embedding_kind", record.default_embedding_kind
                ),
                model=fields.get(
                    "default_embedding_model", record.default_embedding_model
                ),
                allowed_models=effective_allowed,
                role="embedding",
            )
        if record.role == "admin":
            fields = {k: v for k, v in fields.items() if k not in _ADMIN_FORCED_FLAGS}
        record = await self.repo.update(record, fields)
        return ApiKeyResponse.model_validate(record)

    async def revoke(self, key_id: uuid.UUID) -> ApiKeyResponse:
        record = await self.repo.get_by_id(key_id)
        if record is None:
            raise NotFoundException("ApiKey not found")
        if record.revoked_at is not None:
            raise BadRequestException("ApiKey already revoked.")
        record = await self.repo.revoke(record)
        return ApiKeyResponse.model_validate(record)
