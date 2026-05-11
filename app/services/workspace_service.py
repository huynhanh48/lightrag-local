"""Workspace lifecycle: create + list.

State of truth split across two places:
* `WorkspaceRegistry` — in-process cache of LightRAG instances (fast lookups).
* `workspaces` table  — persistent metadata (which (kind, model) is bound,
                        who created the workspace, when).

Resolution order for the bound (kind, model) pair, per role (LLM /
embedding):
    1. explicit value in CreateWorkspaceRequest
    2. caller's API-key default
    3. global Settings default

Embedding dim is auto-detected at creation time by hitting the resolved
embedding provider once with a "probe" string — that ties the dim to the
actual model output, so the pgvector column the LightRAG factory creates
can never disagree with the embedding function.
"""

from __future__ import annotations

import logging
import os
import shutil

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.permissions import ClientPermissions
from app.db.database import get_db
from app.db.postgres import (
    PostgresConfig,
    drop_workspace_graph,
    drop_workspace_schema,
    has_workspace_artifacts,
)
from app.exception import BadRequestException, NotFoundException
from app.integrations.deps import get_minio_adapter, get_workspace_registry
from app.integrations.minio_adapter import MinIOAdapter
from app.models.document import Document
from app.models.workspace import Workspace
from app.repositories.document import DocumentRepository
from app.repositories.workspace import WorkspaceRepository
from app.schema.document import DocumentListResponse, DocumentResponse
from app.schema.workspace import (
    CreateWorkspaceRequest,
    WorkspaceInfo,
    WorkspaceListResponse,
)
from app.utils.path_guard import safe_join, validate_workspace_name
from RAGOrchestrator.Adapters.providers import ChatProvider, build_provider
from RAGOrchestrator.WorkspaceRegistry import WorkspaceRegistry

logger = logging.getLogger(__name__)


class WorkspaceService:
    def __init__(
        self,
        db: AsyncSession = Depends(get_db),
        registry: WorkspaceRegistry = Depends(get_workspace_registry),
        settings: Settings = Depends(get_settings),
        minio: MinIOAdapter = Depends(get_minio_adapter),
    ) -> None:
        self.db = db
        self._registry = registry
        self._settings = settings
        self._minio = minio
        self._repo = WorkspaceRepository(db=db)
        self._doc_repo = DocumentRepository(db=db)

    def _storage_root(self) -> str:
        return os.path.join(self._settings.storage_root, "lightrag")

    def _resolve_kind(
        self,
        explicit: str | None,
        client_default: str | None,
        role: str,
    ) -> str:
        kind = explicit or client_default or self._settings.default_provider_kind
        if kind not in ("azure", "ollama"):
            raise BadRequestException(
                f"Invalid {role} provider kind {kind!r}. Expected 'azure' or 'ollama'."
            )
        return kind

    async def _detect_embedding_dim(self, provider: ChatProvider, model: str) -> int:
        try:
            vectors = await provider.embeddings(model=model, prompt="probe")
        except BadRequestException:
            raise
        except Exception as exc:
            raise BadRequestException(
                f"Cannot probe embedding model {model!r}: {exc}"
            ) from exc
        if not vectors or not vectors[0]:
            raise BadRequestException(f"Embedding model {model!r} returned no data.")
        return len(vectors[0])

    async def create(
        self,
        request: CreateWorkspaceRequest,
        client: ClientPermissions,
    ) -> WorkspaceInfo:
        try:
            name = validate_workspace_name(request.name)
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc

        existing = await self._repo.get_by_name(name)
        if existing is not None:
            raise BadRequestException(
                f"Workspace {name!r} already exists; bound to "
                f"{existing.bound_llm_kind}/{existing.bound_llm_model} + "
                f"{existing.bound_embedding_kind}/{existing.bound_embedding_model}."
            )

        # Orphan detection — DB row is missing but Postgres schema / AGE graph
        # left over from a previous incomplete run will make LightRAG bootstrap
        # slow (it re-runs every ALTER TABLE migration). Wipe first so the
        # fresh bootstrap runs against an empty slate.
        pg_config = self._build_pg_config()
        if pg_config is not None and await has_workspace_artifacts(pg_config, name):
            logger.warning(
                "Orphan artifacts detected for workspace %s — wiping before bootstrap.",
                name,
            )
            await self._wipe_workspace_artifacts(name, pg_config=pg_config)

        llm_kind = self._resolve_kind(request.llm_kind, client.default_llm_kind, "LLM")
        embedding_kind = self._resolve_kind(
            request.embedding_kind, client.default_embedding_kind, "embedding"
        )
        bound_llm = (
            request.llm_model
            or client.default_llm_model
            or self._settings.default_llm_model
        )
        bound_embedding = (
            request.embedding_model
            or client.default_embedding_model
            or self._settings.default_embedding_model
        )
        if not bound_llm:
            raise BadRequestException("No LLM model resolved.")
        if not bound_embedding:
            raise BadRequestException("No embedding model resolved.")

        llm_provider = build_provider(llm_kind, self._settings)
        embedding_provider = build_provider(embedding_kind, self._settings)
        embedding_dim = await self._detect_embedding_dim(
            embedding_provider, bound_embedding
        )

        # Release the SQLAlchemy implicit transaction before LightRAG bootstrap.
        # Reason: the read above keeps an "idle in transaction" session open,
        # and LightRAG runs `CREATE INDEX CONCURRENTLY` on its own asyncpg pool
        # — Postgres rule says CONCURRENTLY waits for every open transaction
        # to finish, so without this rollback the request deadlocks for minutes.
        await self.db.rollback()

        storage_path = safe_join(self._storage_root(), name)
        await self._registry.get_or_create(
            name,
            llm_provider=llm_provider,
            llm_model=bound_llm,
            embedding_provider=embedding_provider,
            embedding_model=bound_embedding,
            embedding_dim=embedding_dim,
        )
        record = Workspace(
            name=name,
            bound_llm_kind=llm_kind,
            bound_llm_model=bound_llm,
            bound_embedding_kind=embedding_kind,
            bound_embedding_model=bound_embedding,
            embedding_dim=embedding_dim,
            created_by_api_key_id=client.api_key_id,
        )
        record = await self._repo.create(record)
        return WorkspaceInfo(
            name=record.name,
            storage_path=storage_path,
            bound_llm_kind=record.bound_llm_kind,
            bound_llm_model=record.bound_llm_model,
            bound_embedding_kind=record.bound_embedding_kind,
            bound_embedding_model=record.bound_embedding_model,
            embedding_dim=record.embedding_dim,
            created_at=record.created_at,
        )

    async def ensure_loaded(self, name: str) -> None:
        """Warm the registry cache for a workspace from its DB row.

        No-op when already cached. Idempotent across restarts: the LightRAG
        factory binds to the existing Postgres schema, so calling this twice
        with the same DB row produces the same in-process instance.
        """
        if self._registry.get_cached(name) is not None:
            return
        record = await self._repo.get_by_name(name)
        if record is None:
            raise NotFoundException(f"Workspace {name!r} not found.")
        # Snapshot every field before rollback. AsyncSession expires loaded
        # attributes on rollback; re-fetching one during the LightRAG bootstrap
        # below triggers `MissingGreenlet` (sync IO from async engine).
        llm_kind = record.bound_llm_kind
        llm_model = record.bound_llm_model
        embedding_kind = record.bound_embedding_kind
        embedding_model = record.bound_embedding_model
        embedding_dim = record.embedding_dim

        llm_provider = build_provider(llm_kind, self._settings)
        embedding_provider = build_provider(embedding_kind, self._settings)
        # Release implicit tx before LightRAG bootstrap (CREATE INDEX CONCURRENTLY
        # would deadlock against an open SQLAlchemy transaction).
        await self.db.rollback()
        await self._registry.get_or_create(
            name,
            llm_provider=llm_provider,
            llm_model=llm_model,
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            embedding_dim=embedding_dim,
        )

    async def get(self, name: str) -> WorkspaceInfo:
        record = await self._repo.get_by_name(name)
        if record is None:
            raise NotFoundException(f"Workspace {name!r} not found.")
        return WorkspaceInfo(
            name=record.name,
            storage_path=safe_join(self._storage_root(), record.name),
            bound_llm_kind=record.bound_llm_kind,
            bound_llm_model=record.bound_llm_model,
            bound_embedding_kind=record.bound_embedding_kind,
            bound_embedding_model=record.bound_embedding_model,
            embedding_dim=record.embedding_dim,
            created_at=record.created_at,
        )

    async def list(self) -> WorkspaceListResponse:
        records = await self._repo.list()
        root = self._storage_root()
        items = [
            WorkspaceInfo(
                name=r.name,
                storage_path=safe_join(root, r.name),
                bound_llm_kind=r.bound_llm_kind,
                bound_llm_model=r.bound_llm_model,
                bound_embedding_kind=r.bound_embedding_kind,
                bound_embedding_model=r.bound_embedding_model,
                embedding_dim=r.embedding_dim,
                created_at=r.created_at,
            )
            for r in records
        ]
        return WorkspaceListResponse(workspaces=items)

    async def list_documents(self, name: str) -> DocumentListResponse:
        try:
            name = validate_workspace_name(name)
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc
        if await self._repo.get_by_name(name) is None:
            raise NotFoundException(f"Workspace {name!r} not found.")
        records: list[Document] = await self._doc_repo.list_for_workspace(name)
        return DocumentListResponse(
            items=[self._to_document_response(r) for r in records]
        )

    def _to_document_response(self, record: Document) -> DocumentResponse:
        response = DocumentResponse.model_validate(record)
        if record.object_key:
            try:
                url = self._minio.presigned_get_url(record.object_key)
            except Exception as exc:
                logger.warning(
                    "Presigned URL failed for %s: %s", record.object_key, exc
                )
                url = None
            response = response.model_copy(update={"download_url": url})
        return response

    async def delete(self, name: str) -> None:
        """Wipe a workspace end-to-end.

        Order matters:
          1. Evict from in-process registry so live queries fail fast.
          2. Drop the Postgres schema + the AGE graph.
          3. Delete `documents` and `workspaces` rows.
          4. Remove the on-disk storage folder.
        """
        try:
            name = validate_workspace_name(name)
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc
        if await self._repo.get_by_name(name) is None:
            raise NotFoundException(f"Workspace {name!r} not found.")

        # Release implicit tx before asyncpg-side DDL (DROP SCHEMA CASCADE) to
        # avoid waiting on our own session's transaction-id lock.
        await self.db.rollback()
        self._registry.evict(name)
        await self._wipe_workspace_artifacts(name)
        await self._doc_repo.delete_for_workspace(name)
        record = await self._repo.get_by_name(name)
        if record is not None:
            await self.db.delete(record)
            await self.db.commit()
        logger.info("Deleted workspace %s (schema + graph + rows + storage)", name)

    async def _wipe_workspace_artifacts(
        self,
        name: str,
        *,
        pg_config: PostgresConfig | None = None,
    ) -> None:
        """Drop Postgres schema + AGE graph + storage folder for a workspace.

        Idempotent — every step is `IF EXISTS` / best-effort, so it's safe
        to call when the workspace doesn't exist in any of those places.
        Does NOT touch the `workspaces` or `documents` DB rows; the caller
        decides whether to remove those.
        """
        pg_config = pg_config if pg_config is not None else self._build_pg_config()
        if pg_config is not None:
            await drop_workspace_graph(pg_config, name)
            await drop_workspace_schema(pg_config, name)
        storage_dir = safe_join(self._storage_root(), name)
        if os.path.isdir(storage_dir):
            shutil.rmtree(storage_dir, ignore_errors=True)

    def _build_pg_config(self) -> PostgresConfig | None:
        if not self._settings.pg_enabled:
            return None
        return PostgresConfig(
            host=self._settings.pg_host,
            port=self._settings.pg_port,
            user=self._settings.pg_user,
            password=self._settings.pg_password,
            database=self._settings.pg_database,
            max_connections=self._settings.pg_max_connections,
            schema_prefix=self._settings.pg_schema_prefix,
        )
