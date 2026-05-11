"""Composition root — instantiate adapters/factory/registry/pipelines once
and hand them to FastAPI as request-scoped dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass

from RAGOrchestrator.Adapters.ocr_adapter import OCRAdapter, build_default_ocr_adapter
from RAGOrchestrator.Adapters.pdf_adapter import PDFAdapter
from RAGOrchestrator.HandlePiple.DocumentDedupStore import DocumentDedupStore
from RAGOrchestrator.HandlePiple.SearchPipeline import SearchPipeline
from RAGOrchestrator.HandlePiple.UpdateDocumentPipeline import UpdateDocumentPipeline
from RAGOrchestrator.InputProcessor import InputProcessor
from RAGOrchestrator.InputProcessor.DocxStrategy import DocxStrategy
from RAGOrchestrator.InputProcessor.ImageStrategy import ImageStrategy
from RAGOrchestrator.InputProcessor.PDFStrategy import PDFStrategy
from RAGOrchestrator.InputProcessor.TextStrategy import TextStrategy
from RAGOrchestrator.LightRAGFactory import LightRAGFactory, LightRAGFactoryConfig
from RAGOrchestrator.LightRAGWorkspace import LightRAGParent
from RAGOrchestrator.WorkspaceRegistry import WorkspaceRegistry

from app.core.config import Settings, get_settings
from app.db.postgres import PostgresConfig
from app.integrations.minio_adapter import MinIOAdapter


@dataclass
class Container:
    settings: Settings
    pdf_adapter: PDFAdapter
    ocr_adapter: OCRAdapter
    input_processor: InputProcessor
    parent: LightRAGParent
    registry: WorkspaceRegistry
    search_pipeline: SearchPipeline
    update_pipeline: UpdateDocumentPipeline
    dedup_store: DocumentDedupStore
    pg_config: PostgresConfig | None
    minio_adapter: MinIOAdapter


def build_container() -> Container:
    settings = get_settings()

    pdf_adapter = PDFAdapter(max_pages=settings.max_pdf_pages)
    ocr_adapter = build_default_ocr_adapter(
        primary=settings.ocr_primary_engine,
        languages_paddle=settings.ocr_paddle_lang,
        languages_tesseract=settings.ocr_tesseract_lang,
        use_gpu=settings.ocr_use_gpu,
        min_chars=settings.ocr_min_chars,
    )
    if settings.ocr_preload:
        # Best-effort warmup — failures are logged inside warmup() and never
        # block boot, so missing engines remain non-fatal.
        ocr_adapter.warmup()

    input_processor = InputProcessor(
        strategies={
            "text": TextStrategy(),
            "pdf": PDFStrategy(pdf_adapter=pdf_adapter, ocr_adapter=ocr_adapter),
            "image": ImageStrategy(ocr_adapter=ocr_adapter, preprocess=True),
            "docx": DocxStrategy(ocr_adapter=ocr_adapter),
        }
    )

    pg_config: PostgresConfig | None = None
    if settings.pg_enabled:
        pg_config = PostgresConfig(
            host=settings.pg_host,
            port=settings.pg_port,
            user=settings.pg_user,
            password=settings.pg_password,
            database=settings.pg_database,
            max_connections=settings.pg_max_connections,
            schema_prefix=settings.pg_schema_prefix,
        )

    factory = LightRAGFactory(
        config=LightRAGFactoryConfig(
            storage_root=f"{settings.storage_root}/lightrag",
            embedding_dim=settings.embedding_dim,
            chunk_token_size=settings.rag_chunk_token_size,
            entity_extract_max_gleaning=settings.rag_entity_gleaning,
            language=settings.rag_language,
            llm_max_async=settings.llm_max_async,
            llm_timeout_seconds=settings.llm_timeout_seconds,
            max_token_size=settings.rag_max_token_size,
            llm_num_predict=settings.llm_num_predict,
            pg_config=pg_config,
        )
    )
    parent = LightRAGParent()
    registry = WorkspaceRegistry(factory=factory, parent=parent)

    dedup_store = DocumentDedupStore(storage_root=f"{settings.storage_root}/lightrag")

    minio_adapter = MinIOAdapter(
        endpoint=settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        bucket=settings.minio_bucket,
        secure=settings.minio_secure,
        region=settings.minio_region,
    )
    minio_adapter.ensure_bucket()

    search_pipeline = SearchPipeline(registry=registry, input_processor=input_processor)
    update_pipeline = UpdateDocumentPipeline(
        registry=registry,
        input_processor=input_processor,
        dedup_store=dedup_store,
    )

    return Container(
        settings=settings,
        pdf_adapter=pdf_adapter,
        ocr_adapter=ocr_adapter,
        input_processor=input_processor,
        parent=parent,
        registry=registry,
        search_pipeline=search_pipeline,
        update_pipeline=update_pipeline,
        dedup_store=dedup_store,
        pg_config=pg_config,
        minio_adapter=minio_adapter,
    )


_container: Container | None = None


def get_container() -> Container:
    global _container
    if _container is None:
        _container = build_container()
    return _container
