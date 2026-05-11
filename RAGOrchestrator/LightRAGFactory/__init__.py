"""Factory Pattern — build a LightRAGWorkspace given a workspace name and config.

The factory does NOT instantiate raw LightRAG objects directly. Instead it
delegates to LightRAGAdapter, keeping all third-party usage behind one seam
(per AGENTS.MD §6.6 Adapter Pattern, §11 security: no direct dependency leak).

Two storage profiles are supported:

* `pg_config is None`         → file-based storage under `storage/lightrag/<name>`.
* `pg_config is not None`     → Postgres-backed (KV / vector / doc-status /
                                graph). Each workspace lives in its own schema
                                `<schema_prefix><name>` for the relational
                                tables, plus its own Apache AGE graph
                                (`<name>_<namespace>`), so tables and graphs
                                of different tenants never collide.
"""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from typing import Any

from RAGOrchestrator.Adapters.lightrag_adapter import LightRAGAdapter
from RAGOrchestrator.Adapters.providers import ChatProvider
from RAGOrchestrator.LightRAGWorkspace import LightRAGWorkspace

from app.db.postgres import PostgresConfig, ensure_workspace_schema

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LightRAGFactoryConfig:
    """Defaults used when a workspace doesn't override per-instance.

    Storage layout follows AGENTS.MD §3 — one folder per workspace, never
    a global combined store.
    """

    storage_root: str = "storage/lightrag"
    embedding_dim: int = 1024
    # LightRAG extraction tuning — propagated to every workspace's adapter.
    chunk_token_size: int = 800
    entity_extract_max_gleaning: int = 1
    language: str = "Vietnamese"
    # Caps on LightRAG's LLM worker pool (see Settings.llm_*). Default to one
    # worker with a 600s per-call timeout — safe for 7B-class local models.
    llm_max_async: int = 1
    llm_timeout_seconds: int = 600
    # Ollama `num_ctx` and `num_predict` — see Settings docstrings.
    max_token_size: int = 4096
    llm_num_predict: int = 2048
    # When set, LightRAG persists KV / vector / doc-status into Postgres,
    # one schema per workspace. None ⇒ file-based defaults.
    pg_config: PostgresConfig | None = None


class LightRAGFactory:
    def __init__(self, config: LightRAGFactoryConfig | None = None) -> None:
        self._config = config or LightRAGFactoryConfig()
        # Serialises the env-var swap + ClientManager reset so two workspaces
        # never interleave their PG bootstrap inside the same process.
        self._pg_lock = asyncio.Lock()

    async def create_workspace(
        self,
        name: str,
        *,
        llm_provider: ChatProvider,
        llm_model: str,
        embedding_provider: ChatProvider,
        embedding_model: str,
        embedding_dim: int | None = None,
    ) -> LightRAGWorkspace:
        # AGENTS.MD §3: each workspace MUST get its own storage path. The
        # working_dir is still used for NetworkX graph files even when KV /
        # vector / doc-status live in Postgres.
        working_dir = os.path.join(self._config.storage_root, name)
        os.makedirs(working_dir, exist_ok=True)

        resolved_dim = embedding_dim or self._config.embedding_dim

        common_kwargs: dict[str, Any] = dict(
            working_dir=working_dir,
            llm_provider=llm_provider,
            llm_model=llm_model,
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            embedding_dim=resolved_dim,
            chunk_token_size=self._config.chunk_token_size,
            entity_extract_max_gleaning=self._config.entity_extract_max_gleaning,
            language=self._config.language,
            llm_max_async=self._config.llm_max_async,
            llm_timeout_seconds=self._config.llm_timeout_seconds,
            max_token_size=self._config.max_token_size,
            llm_num_predict=self._config.llm_num_predict,
        )

        if self._config.pg_config is not None:
            adapter = await self._build_pg_adapter(name=name, **common_kwargs)
        else:
            adapter = LightRAGAdapter(**common_kwargs)
            await adapter.initialize()

        return LightRAGWorkspace(name=name, rag_client=adapter)

    async def _build_pg_adapter(
        self, *, name: str, **adapter_kwargs: Any
    ) -> LightRAGAdapter:
        """Bootstrap a Postgres-backed adapter pinned to its own schema."""
        pg_config = self._config.pg_config
        assert pg_config is not None  # narrowed by caller

        schema = await ensure_workspace_schema(pg_config, name)

        async with self._pg_lock:
            # LightRAG's ClientManager is a process-wide singleton — first
            # init wins. To give each workspace its own pool with its own
            # `search_path`, we reset the singleton before constructing the
            # next adapter. Earlier adapters keep working because their
            # storages already hold a reference to their own pool.
            self._reset_lightrag_pg_singleton()
            self._set_pg_env(pg_config, schema)

            adapter = LightRAGAdapter(
                storage_backend="postgres",
                workspace=name,
                **adapter_kwargs,
            )
            await adapter.initialize()
            logger.info("Initialised PG-backed workspace %s in schema %s", name, schema)
            return adapter

    @staticmethod
    def _set_pg_env(pg_config: PostgresConfig, schema: str) -> None:
        """Set the env vars `lightrag.kg.postgres_impl.ClientManager` reads.

        `POSTGRES_SERVER_SETTINGS` is parsed by LightRAG as `key=value&key=value`
        and passed to asyncpg's `create_pool(server_settings=...)`. Setting
        `search_path` here is what pins every connection in the pool to the
        workspace's schema, so LightRAG's `CREATE TABLE` statements land
        inside it.
        """
        os.environ["POSTGRES_HOST"] = pg_config.host
        os.environ["POSTGRES_PORT"] = str(pg_config.port)
        os.environ["POSTGRES_USER"] = pg_config.user
        os.environ["POSTGRES_PASSWORD"] = pg_config.password
        os.environ["POSTGRES_DATABASE"] = pg_config.database
        os.environ["POSTGRES_MAX_CONNECTIONS"] = str(pg_config.max_connections)
        # Keep `public` in the path so the `vector` type stays resolvable;
        # `ag_catalog` is included so AGE's `cypher(...)` and `agtype`
        # work without LightRAG having to re-set the path on every call.
        # The workspace schema sits first so all CREATE TABLEs land inside
        # it. PGGraphStorage still calls `SET search_path = ag_catalog,
        # "$user", public` per graph operation; that override is cleared
        # by LightRAG's pool-checkout reset, restoring this default.
        os.environ["POSTGRES_SERVER_SETTINGS"] = (
            f"search_path={schema},ag_catalog,public"
        )
        # Clear any global workspace override so each LightRAG instance keeps
        # the per-workspace name we pass in — avoids the `PG_WORKSPACE`
        # global-takeover branch in PGKVStorage.
        os.environ.pop("POSTGRES_WORKSPACE", None)
        os.environ.pop("PG_WORKSPACE", None)

    @staticmethod
    def _reset_lightrag_pg_singleton() -> None:
        """Force `ClientManager` to mint a fresh pool on next `get_client()`.

        Existing adapters keep their own `self.db` reference, so resetting
        the singleton does not disturb them — it only changes which pool
        the *next* adapter gets attached to.
        """
        try:
            from lightrag.kg import postgres_impl
        except ImportError:
            return
        manager: Any = getattr(postgres_impl, "ClientManager", None)
        if manager is None:
            return
        instances = getattr(manager, "_instances", None)
        if not isinstance(instances, dict):
            return
        instances["db"] = None
        instances["ref_count"] = 0
        instances["vector_signature"] = None
        _patch_check_table_exists()


def _patch_check_table_exists() -> None:
    """Make `PostgreSQLDB.check_table_exists` respect the current `search_path`.

    LightRAG's stock implementation queries `information_schema.tables`
    without a schema filter, so once workspace A's tables exist in schema
    `ws_a`, workspace B (whose connection uses `search_path=ws_b,public`)
    sees those tables and assumes its own schema is already provisioned.
    The result is `setup_table` skipping creation in `ws_b` and then
    failing the next `SELECT … FROM lightrag_vdb_entity` because that
    table really does not exist in `ws_b`.

    Patching once is enough — the method is plain `async def`, no
    decorators or descriptors that would resist monkey-patching. We
    guard against double-patching with a sentinel attribute.
    """
    try:
        from lightrag.kg import postgres_impl
    except ImportError:
        return
    db_cls: Any = getattr(postgres_impl, "PostgreSQLDB", None)
    if db_cls is None or getattr(db_cls, "_check_table_exists_schema_aware", False):
        return

    async def check_table_exists(self: Any, table_name: str) -> bool:
        query = """
            SELECT EXISTS (
                SELECT FROM information_schema.tables
                WHERE table_name = $1
                  AND table_schema = ANY(current_schemas(false))
            )
        """
        result = await self.query(query, [table_name.lower()])
        return result.get("exists", False) if result else False

    db_cls.check_table_exists = check_table_exists
    db_cls._check_table_exists_schema_aware = True


__all__ = ["LightRAGFactory", "LightRAGFactoryConfig"]
