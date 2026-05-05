"""Composition root — instantiate adapters/factory/registry/pipelines once
and hand them to FastAPI as request-scoped dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass

from RAGOrchestrator.Adapters.ocr_adapter import OCRAdapter, build_default_ocr_adapter
from RAGOrchestrator.Adapters.ollama_adapter import OllamaAdapter
from RAGOrchestrator.Adapters.pdf_adapter import PDFAdapter
from RAGOrchestrator.HandlePiple.SearchPipeline import SearchPipeline
from RAGOrchestrator.HandlePiple.UpdateDocumentPipeline import UpdateDocumentPipeline
from RAGOrchestrator.InputProcessor import InputProcessor
from RAGOrchestrator.InputProcessor.ImageStrategy import ImageStrategy
from RAGOrchestrator.InputProcessor.PDFStrategy import PDFStrategy
from RAGOrchestrator.InputProcessor.TextStrategy import TextStrategy
from RAGOrchestrator.LightRAGFactory import LightRAGFactory, LightRAGFactoryConfig
from RAGOrchestrator.LightRAGWorkspace import LightRAGParent
from RAGOrchestrator.WorkspaceRegistry import WorkspaceRegistry

from app.core.config import Settings, get_settings


@dataclass
class Container:
    settings: Settings
    ollama: OllamaAdapter
    pdf_adapter: PDFAdapter
    ocr_adapter: OCRAdapter
    input_processor: InputProcessor
    parent: LightRAGParent
    registry: WorkspaceRegistry
    search_pipeline: SearchPipeline
    update_pipeline: UpdateDocumentPipeline


def build_container() -> Container:
    settings = get_settings()

    ollama = OllamaAdapter(host=settings.ollama_host)
    pdf_adapter = PDFAdapter()
    ocr_adapter = build_default_ocr_adapter(
        primary=settings.ocr_primary_engine,
        languages_paddle=settings.ocr_paddle_lang,
        languages_tesseract=settings.ocr_tesseract_lang,
        use_gpu=settings.ocr_use_gpu,
    )

    input_processor = InputProcessor(
        strategies={
            "text": TextStrategy(),
            "pdf": PDFStrategy(pdf_adapter=pdf_adapter, ocr_adapter=ocr_adapter),
            "image": ImageStrategy(ocr_adapter=ocr_adapter),
        }
    )

    factory = LightRAGFactory(
        config=LightRAGFactoryConfig(
            storage_root=f"{settings.storage_root}/lightrag",
            llm_model=settings.default_llm_model,
            embedding_model=settings.default_embedding_model,
            embedding_dim=settings.embedding_dim,
            ollama_host=settings.ollama_host,
        )
    )
    parent = LightRAGParent()
    registry = WorkspaceRegistry(factory=factory, parent=parent)

    search_pipeline = SearchPipeline(registry=registry, input_processor=input_processor)
    update_pipeline = UpdateDocumentPipeline(registry=registry, input_processor=input_processor)

    return Container(
        settings=settings,
        ollama=ollama,
        pdf_adapter=pdf_adapter,
        ocr_adapter=ocr_adapter,
        input_processor=input_processor,
        parent=parent,
        registry=registry,
        search_pipeline=search_pipeline,
        update_pipeline=update_pipeline,
    )


_container: Container | None = None


def get_container() -> Container:
    global _container
    if _container is None:
        _container = build_container()
    return _container
