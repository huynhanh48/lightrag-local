"""FastAPI Depends factories for engine adapters and pipelines.

Services declare these as constructor parameters via Depends, so the
composition root stays implementation-private and tests can override any
single adapter without rebuilding the entire Container.
"""

from __future__ import annotations

from fastapi import Depends

from app.integrations.minio_adapter import MinIOAdapter
from app.services.container import Container, get_container
from RAGOrchestrator.Adapters.ocr_adapter import OCRAdapter
from RAGOrchestrator.HandlePiple.SearchPipeline import SearchPipeline
from RAGOrchestrator.HandlePiple.UpdateDocumentPipeline import UpdateDocumentPipeline
from RAGOrchestrator.WorkspaceRegistry import WorkspaceRegistry


def get_ocr_adapter(
    container: Container = Depends(get_container),
) -> OCRAdapter:
    return container.ocr_adapter


def get_workspace_registry(
    container: Container = Depends(get_container),
) -> WorkspaceRegistry:
    return container.registry


def get_search_pipeline(
    container: Container = Depends(get_container),
) -> SearchPipeline:
    return container.search_pipeline


def get_update_pipeline(
    container: Container = Depends(get_container),
) -> UpdateDocumentPipeline:
    return container.update_pipeline


def get_minio_adapter(
    container: Container = Depends(get_container),
) -> MinIOAdapter:
    return container.minio_adapter
