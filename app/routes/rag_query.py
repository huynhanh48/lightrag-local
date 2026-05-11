"""Workspace search endpoints. Read-only — never auto-indexes user files."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.permissions import ClientPermissions
from app.core.security import require_client
from app.schema.rag import SearchResponse, SearchTextRequest
from app.services.rag_query_service import RAGQueryService

ragQueryRouter = APIRouter(prefix="/v1/workspaces", tags=["rag"])


@ragQueryRouter.post(
    "/{workspace}/search",
    response_model=SearchResponse,
    summary="Search a workspace with a text query",
)
async def search_text(
    workspace: str,
    request: SearchTextRequest,
    client: ClientPermissions = Depends(require_client),
    service: RAGQueryService = Depends(),
) -> SearchResponse:
    return await service.search_text(
        workspace=workspace, request=request, client=client
    )


@ragQueryRouter.post(
    "/{workspace}/search-file",
    response_model=SearchResponse,
    summary="Search a workspace with an uploaded file",
)
async def search_file(
    workspace: str,
    file: UploadFile = File(...),
    return_sources: bool = Form(True),
    mode: str = Form("hybrid"),
    client: ClientPermissions = Depends(require_client),
    service: RAGQueryService = Depends(),
) -> SearchResponse:
    payload = await file.read()
    return await service.search_file(
        workspace=workspace,
        filename=file.filename,
        content_type=file.content_type,
        payload=payload,
        mode=mode,
        return_sources=return_sources,
        client=client,
    )
