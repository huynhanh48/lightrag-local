"""Read-only workspace search service — never auto-indexes user input."""

from __future__ import annotations

from typing import Any

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.permissions import ClientPermissions, workspace_allowed
from app.exception import BadRequestException, ForbiddenException
from app.integrations.deps import get_search_pipeline
from app.schema.rag import SearchResponse, SearchTextRequest
from app.services.workspace_service import WorkspaceService
from app.utils.file_type import detect_input_type
from app.utils.file_validator import (
    FileValidationError,
    SizeLimits,
    enforce_size_limit,
    validate_magic_bytes,
)
from app.utils.path_guard import validate_workspace_name
from RAGOrchestrator.Adapters.providers import build_provider
from RAGOrchestrator.HandlePiple.SearchPipeline import SearchPipeline


class RAGQueryService:
    def __init__(
        self,
        search_pipeline: SearchPipeline = Depends(get_search_pipeline),
        settings: Settings = Depends(get_settings),
        workspace_service: WorkspaceService = Depends(WorkspaceService),
    ) -> None:
        self._pipeline = search_pipeline
        self._settings = settings
        self._workspace_service = workspace_service

    def _resolve_llm_override(
        self, client: ClientPermissions
    ) -> tuple[Any, str | None]:
        """Resolve (provider, model) override from the API key's defaults.

        Returns (None, None) if the key has no defaults — in that case
        the workspace's bound LLM is used as-is.
        """
        if not client.default_llm_kind or not client.default_llm_model:
            return None, None
        try:
            provider = build_provider(client.default_llm_kind, self._settings)
        except BadRequestException:
            return None, None
        return provider, client.default_llm_model

    def _size_limits(self) -> SizeLimits:
        s = self._settings
        return SizeLimits(
            pdf_mb=s.max_pdf_mb,
            image_mb=s.max_image_mb,
            docx_mb=s.max_docx_mb,
            text_mb=s.max_text_mb,
        )

    def _check_workspace(self, client: ClientPermissions, workspace: str) -> str:
        try:
            workspace = validate_workspace_name(workspace)
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc
        if not client.can_query:
            raise ForbiddenException("Client not allowed to query.")
        if not workspace_allowed(client, workspace):
            raise ForbiddenException(f"Workspace not allowed: {workspace}")
        return workspace

    @staticmethod
    def _check_input_perm(client: ClientPermissions, input_type: str) -> None:
        if input_type == "text" and not client.can_use_text:
            raise ForbiddenException("Text input not allowed.")
        if input_type == "pdf" and not client.can_use_pdf:
            raise ForbiddenException("PDF input not allowed.")
        if input_type == "image" and not client.can_use_image:
            raise ForbiddenException("Image input not allowed.")
        if input_type == "docx" and not client.can_use_docx:
            raise ForbiddenException("DOCX input not allowed.")

    async def search_text(
        self,
        *,
        workspace: str,
        request: SearchTextRequest,
        client: ClientPermissions,
    ) -> SearchResponse:
        workspace = self._check_workspace(client, workspace)
        self._check_input_perm(client, "text")
        result = await self._run(
            workspace=workspace,
            input_type="text",
            body=request.text,
            mode=request.mode,
            return_sources=request.return_sources,
            client=client,
        )
        return SearchResponse(**result)

    async def search_file(  # noqa: PLR0913
        self,
        *,
        workspace: str,
        filename: str | None,
        content_type: str | None,
        payload: bytes,
        mode: str,
        return_sources: bool,
        client: ClientPermissions,
    ) -> SearchResponse:
        workspace = self._check_workspace(client, workspace)

        try:
            input_type = detect_input_type(filename, content_type)
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc

        self._check_input_perm(client, input_type)
        if input_type == "image" and not client.can_use_ocr:
            raise ForbiddenException("OCR permission required for image input.")

        max_total = self._settings.max_upload_mb * 1024 * 1024
        if len(payload) > max_total:
            raise BadRequestException(
                f"File exceeds global {self._settings.max_upload_mb} MB limit."
            )

        try:
            enforce_size_limit(payload, input_type, self._size_limits())
            validate_magic_bytes(payload, input_type)
        except FileValidationError as exc:
            raise BadRequestException(str(exc)) from exc

        body: bytes | str = payload
        if input_type == "text":
            body = payload.decode("utf-8", errors="replace")

        result = await self._run(
            workspace=workspace,
            input_type=input_type,
            body=body,
            mode=mode,
            return_sources=return_sources,
            client=client,
        )
        return SearchResponse(**result)

    async def _run(  # noqa: PLR0913
        self,
        *,
        workspace: str,
        input_type: str,
        body: bytes | str,
        mode: str,
        return_sources: bool,
        client: ClientPermissions,
    ) -> dict[str, object]:
        await self._workspace_service.ensure_loaded(workspace)
        provider_override, model_override = self._resolve_llm_override(client)
        try:
            return await self._pipeline.run(
                workspace_name=workspace,
                input_type=input_type,
                input_data=body,
                mode=mode,
                return_sources=return_sources,
                llm_provider_override=provider_override,
                llm_model_override=model_override,
            )
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc
