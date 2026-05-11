"""Document indexing service — owns file validation, permission gating,
and dispatch to the update pipeline.
"""

from __future__ import annotations

import logging
import time

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

from app.core.config import Settings, get_settings
from app.core.permissions import ClientPermissions, workspace_allowed
from app.db.database import get_db
from app.exception import BadRequestException, ForbiddenException
from app.integrations.deps import get_minio_adapter, get_update_pipeline
from app.integrations.minio_adapter import MinIOAdapter
from app.models.document import Document
from app.repositories.document import DocumentRepository
from app.schema.rag import IndexResponse
from app.services.workspace_service import WorkspaceService
from app.utils.file_type import detect_input_type
from app.utils.file_validator import (
    FileValidationError,
    SizeLimits,
    enforce_size_limit,
    validate_magic_bytes,
)
from app.utils.path_guard import validate_workspace_name
from RAGOrchestrator.Adapters.pdf_adapter import PDFTooLargeError
from RAGOrchestrator.HandlePiple.UpdateDocumentPipeline import UpdateDocumentPipeline


class DocumentService:
    def __init__(
        self,
        db: AsyncSession = Depends(get_db),
        update_pipeline: UpdateDocumentPipeline = Depends(get_update_pipeline),
        settings: Settings = Depends(get_settings),
        workspace_service: WorkspaceService = Depends(WorkspaceService),
        minio: MinIOAdapter = Depends(get_minio_adapter),
    ) -> None:
        self._pipeline = update_pipeline
        self._settings = settings
        self._workspace_service = workspace_service
        self._minio = minio
        self._doc_repo = DocumentRepository(db=db)

    def _size_limits(self) -> SizeLimits:
        s = self._settings
        return SizeLimits(
            pdf_mb=s.max_pdf_mb,
            image_mb=s.max_image_mb,
            docx_mb=s.max_docx_mb,
            text_mb=s.max_text_mb,
        )

    @staticmethod
    def _validate_workspace(name: str) -> str:
        try:
            return validate_workspace_name(name)
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc

    @staticmethod
    def _check_admin_workspace(client: ClientPermissions, workspace: str) -> None:
        if not workspace_allowed(client, workspace):
            raise ForbiddenException(f"Workspace not allowed: {workspace}")

    async def index_file(
        self,
        *,
        workspace: str,
        filename: str | None,
        content_type: str | None,
        payload: bytes,
        client: ClientPermissions,
    ) -> IndexResponse:
        workspace = self._validate_workspace(workspace)
        self._check_admin_workspace(client, workspace)

        try:
            input_type = detect_input_type(filename, content_type)
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc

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

        object_key = self._minio.build_object_key(workspace, filename)
        t0 = time.perf_counter()
        self._minio.put_bytes(object_key, payload, content_type=content_type)
        logger.info(
            "[%s] uploaded %s (%d bytes, %s) to MinIO key=%s in %.2fs",
            workspace,
            filename or "<noname>",
            len(payload),
            input_type,
            object_key,
            time.perf_counter() - t0,
        )

        t1 = time.perf_counter()
        result = await self._run_pipeline(
            workspace,
            input_type,
            body,
            filename=filename,
            content_type=content_type,
            object_key=object_key,
        )
        logger.info(
            "[%s] pipeline finished for %s in %.2fs (status=%s, chars=%s)",
            workspace,
            filename or "<noname>",
            time.perf_counter() - t1,
            result.get("status"),
            result.get("chars"),
        )
        return IndexResponse(**result)

    async def index_text(
        self,
        *,
        workspace: str,
        text: str,
        client: ClientPermissions,
    ) -> IndexResponse:
        workspace = self._validate_workspace(workspace)
        self._check_admin_workspace(client, workspace)
        result = await self._run_pipeline(workspace, "text", text)
        return IndexResponse(**result)

    async def _run_pipeline(
        self,
        workspace: str,
        input_type: str,
        body: bytes | str,
        *,
        filename: str | None = None,
        content_type: str | None = None,
        object_key: str | None = None,
    ) -> dict[str, object]:
        await self._workspace_service.ensure_loaded(workspace)
        try:
            result = await self._pipeline.run(
                workspace_name=workspace,
                input_type=input_type,
                input_data=body,
                file_path=filename,
            )
        except PDFTooLargeError as exc:
            await self._record_failure(
                workspace, input_type, filename, content_type, object_key, exc
            )
            raise BadRequestException(str(exc)) from exc
        except ValueError as exc:
            await self._record_failure(
                workspace, input_type, filename, content_type, object_key, exc
            )
            raise BadRequestException(str(exc)) from exc
        except Exception as exc:
            await self._record_failure(
                workspace, input_type, filename, content_type, object_key, exc
            )
            raise

        await self._doc_repo.create(
            Document(
                workspace_name=workspace,
                filename=filename,
                content_type=content_type,
                object_key=object_key,
                input_type=input_type,
                content_hash=str(result.get("content_hash") or ""),
                chars=int(result.get("chars") or 0),
                status=str(result.get("status") or "indexed"),
                error_message=None,
            )
        )
        return result

    async def _record_failure(
        self,
        workspace: str,
        input_type: str,
        filename: str | None,
        content_type: str | None,
        object_key: str | None,
        exc: Exception,
    ) -> None:
        await self._doc_repo.create(
            Document(
                workspace_name=workspace,
                filename=filename,
                content_type=content_type,
                object_key=object_key,
                input_type=input_type,
                content_hash="",
                chars=0,
                status="failed",
                error_message=str(exc)[:1024],
            )
        )
