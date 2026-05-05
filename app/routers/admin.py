"""Admin endpoints (AGENTS.MD §10.3): create workspace + upload/index documents."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.permissions import ClientPermissions
from app.core.security import require_admin
from app.schemas.rag import IndexResponse
from app.schemas.workspace import (
    CreateWorkspaceRequest,
    WorkspaceInfo,
    WorkspaceListResponse,
)
from app.services.container import Container, get_container
from app.utils.file_type import detect_input_type
from app.utils.path_guard import safe_join, validate_workspace_name
from app.utils.text_cleaner import clean_text

router = APIRouter(prefix="/admin", tags=["admin"])


def _container() -> Container:
    return get_container()


@router.post("/workspaces", response_model=WorkspaceInfo, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    request: CreateWorkspaceRequest,
    _: ClientPermissions = Depends(require_admin),
    c: Container = Depends(_container),
    settings: Settings = Depends(get_settings),
) -> WorkspaceInfo:
    name = validate_workspace_name(request.name)
    storage_root = os.path.join(settings.storage_root, "lightrag")
    storage_path = safe_join(storage_root, name)

    # Triggers factory + adapter init via the registry. Cached after first call.
    await c.registry.get_or_create(name)
    return WorkspaceInfo(name=name, storage_path=storage_path)


@router.get("/workspaces", response_model=WorkspaceListResponse)
async def list_workspaces(
    _: ClientPermissions = Depends(require_admin),
    c: Container = Depends(_container),
    settings: Settings = Depends(get_settings),
) -> WorkspaceListResponse:
    storage_root = os.path.join(settings.storage_root, "lightrag")
    items = [
        WorkspaceInfo(name=name, storage_path=safe_join(storage_root, name))
        for name in c.registry.list()
    ]
    return WorkspaceListResponse(workspaces=items)


@router.post(
    "/workspaces/{workspace}/documents",
    response_model=IndexResponse,
    status_code=status.HTTP_201_CREATED,
)
async def index_document(
    workspace: str,
    file: UploadFile = File(...),
    _: ClientPermissions = Depends(require_admin),
    c: Container = Depends(_container),
    settings: Settings = Depends(get_settings),
) -> IndexResponse:
    workspace = validate_workspace_name(workspace)

    try:
        input_type = detect_input_type(file.filename, file.content_type)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    payload = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(payload) > max_bytes:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.max_upload_mb} MB limit.",
        )

    if input_type == "text":
        payload = clean_text(payload.decode("utf-8", errors="replace")).encode("utf-8")

    result = await c.update_pipeline.run(
        workspace_name=workspace,
        input_type=input_type,
        input_data=payload,
    )
    return IndexResponse(**result)


@router.post(
    "/workspaces/{workspace}/documents/text",
    response_model=IndexResponse,
    status_code=status.HTTP_201_CREATED,
)
async def index_text(
    workspace: str,
    text: str = Form(..., min_length=1),
    _: ClientPermissions = Depends(require_admin),
    c: Container = Depends(_container),
) -> IndexResponse:
    workspace = validate_workspace_name(workspace)
    cleaned = clean_text(text)
    result = await c.update_pipeline.run(
        workspace_name=workspace,
        input_type="text",
        input_data=cleaned,
    )
    return IndexResponse(**result)
