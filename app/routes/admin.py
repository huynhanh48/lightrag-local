"""Admin endpoints: workspace lifecycle + document indexing."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.core.permissions import ClientPermissions
from app.core.security import require_admin
from app.schema.document import DocumentListResponse
from app.schema.rag import IndexResponse
from app.schema.workspace import (
    CreateWorkspaceRequest,
    WorkspaceInfo,
    WorkspaceListResponse,
)
from app.services.document_service import DocumentService
from app.services.workspace_service import WorkspaceService

adminRouter = APIRouter(prefix="/admin", tags=["admin"])


@adminRouter.post(
    "/workspaces",
    response_model=WorkspaceInfo,
    status_code=status.HTTP_201_CREATED,
    summary="Create workspace",
)
async def create_workspace(
    request: CreateWorkspaceRequest,
    client: ClientPermissions = Depends(require_admin),
    service: WorkspaceService = Depends(),
) -> WorkspaceInfo:
    return await service.create(request, client)


@adminRouter.get(
    "/workspaces",
    response_model=WorkspaceListResponse,
    summary="List workspaces",
)
async def list_workspaces(
    _: ClientPermissions = Depends(require_admin),
    service: WorkspaceService = Depends(),
) -> WorkspaceListResponse:
    return await service.list()


@adminRouter.post(
    "/workspaces/{workspace}/documents",
    response_model=IndexResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index a document",
)
async def index_document(
    workspace: str,
    file: UploadFile = File(...),
    client: ClientPermissions = Depends(require_admin),
    service: DocumentService = Depends(),
) -> IndexResponse:
    payload = await file.read()
    return await service.index_file(
        workspace=workspace,
        filename=file.filename,
        content_type=file.content_type,
        payload=payload,
        client=client,
    )


@adminRouter.post(
    "/workspaces/{workspace}/documents/text",
    response_model=IndexResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Index a raw text document",
)
async def index_text(
    workspace: str,
    text: str = Form(..., min_length=1),
    client: ClientPermissions = Depends(require_admin),
    service: DocumentService = Depends(),
) -> IndexResponse:
    return await service.index_text(workspace=workspace, text=text, client=client)


@adminRouter.get(
    "/workspaces/{workspace}/documents",
    response_model=DocumentListResponse,
    summary="List uploaded documents in a workspace (name, status, hash)",
)
async def list_documents(
    workspace: str,
    _: ClientPermissions = Depends(require_admin),
    service: WorkspaceService = Depends(),
) -> DocumentListResponse:
    return await service.list_documents(workspace)


@adminRouter.delete(
    "/workspaces/{workspace}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete workspace (DB schema, metadata rows, and storage folder)",
)
async def delete_workspace(
    workspace: str,
    _: ClientPermissions = Depends(require_admin),
    service: WorkspaceService = Depends(),
) -> None:
    await service.delete(workspace)
