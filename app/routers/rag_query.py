"""Workspace search endpoints (AGENTS.MD §10.1, §10.2).

Read-only — search MUST NOT auto-index user files (§5.1).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.permissions import ClientPermissions, workspace_allowed
from app.core.security import require_client
from app.schemas.rag import SearchResponse, SearchTextRequest
from app.services.container import Container, get_container
from app.utils.file_type import detect_input_type
from app.utils.path_guard import validate_workspace_name
from app.utils.text_cleaner import clean_text

router = APIRouter(prefix="/v1/workspaces", tags=["rag"])


def _container() -> Container:
    return get_container()


def _check_workspace(client: ClientPermissions, workspace: str) -> str:
    workspace = validate_workspace_name(workspace)
    if not client.can_query:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Client not allowed to query.")
    if not workspace_allowed(client, workspace):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=f"Workspace not allowed: {workspace}")
    return workspace


def _check_input_perm(client: ClientPermissions, input_type: str) -> None:
    if input_type == "text" and not client.can_use_text:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Text input not allowed.")
    if input_type == "pdf" and not client.can_use_pdf:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="PDF input not allowed.")
    if input_type == "image" and not client.can_use_image:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Image input not allowed.")


@router.post("/{workspace}/search", response_model=SearchResponse)
async def search_text(
    workspace: str,
    request: SearchTextRequest,
    client: ClientPermissions = Depends(require_client),
    c: Container = Depends(_container),
) -> SearchResponse:
    workspace = _check_workspace(client, workspace)
    _check_input_perm(client, "text")

    result = await c.search_pipeline.run(
        workspace_name=workspace,
        input_type="text",
        input_data=request.text,
        mode=request.mode,
        return_sources=request.return_sources,
    )
    return SearchResponse(**result)


@router.post("/{workspace}/search-file", response_model=SearchResponse)
async def search_file(
    workspace: str,
    file: UploadFile = File(...),
    return_sources: bool = Form(True),
    mode: str = Form("hybrid"),
    client: ClientPermissions = Depends(require_client),
    c: Container = Depends(_container),
    settings: Settings = Depends(get_settings),
) -> SearchResponse:
    workspace = _check_workspace(client, workspace)

    try:
        input_type = detect_input_type(file.filename, file.content_type)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    _check_input_perm(client, input_type)
    if input_type in {"pdf", "image"} and not client.can_use_ocr:
        # Image always requires OCR; PDF may need OCR for scanned docs.
        if input_type == "image":
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, detail="OCR permission required for image input."
            )

    payload = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(payload) > max_bytes:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.max_upload_mb} MB limit.",
        )

    if input_type == "text":
        payload = clean_text(payload.decode("utf-8", errors="replace")).encode("utf-8")

    result = await c.search_pipeline.run(
        workspace_name=workspace,
        input_type=input_type,
        input_data=payload,
        mode=mode,
        return_sources=return_sources,
    )
    return SearchResponse(**result)
