"""Postgres helpers: schema-per-workspace + pgvector / AGE bootstrap.

The user's tenancy model is "one schema per workspace". This module owns
all the raw asyncpg work needed to make that real:

* `bootstrap_database` — once at startup, ensure the `vector` and `age`
  extensions are enabled on the target database. AGE backs LightRAG's
  knowledge-graph storage (`PGGraphStorage`); pgvector backs the
  embedding store.
* `ensure_workspace_schema` — idempotently create `<prefix><workspace>`
  before LightRAG initialises against it.
* `drop_workspace_schema` — best-effort cleanup when an admin deletes a
  workspace (not wired yet, exposed for future use).

LightRAG itself opens its own asyncpg pool through `ClientManager`; this
module's connections exist purely for DDL and health checks. They are
short-lived and not pooled.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import asyncpg

logger = logging.getLogger(__name__)

# Workspace names are validated upstream by `validate_workspace_name`, but
# we still defensively enforce a strict identifier shape here because the
# value is interpolated into a SCHEMA name (asyncpg cannot parameterise
# identifiers). This regex matches what the upstream validator already
# allows: lowercase letters, digits, dashes, underscores.
_VALID_NAME = re.compile(r"^[a-z0-9_-]{1,63}$")


@dataclass(frozen=True)
class PostgresConfig:
    host: str
    port: int
    user: str
    password: str
    database: str
    max_connections: int
    schema_prefix: str

    @property
    def dsn(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"

    def schema_for(self, workspace: str) -> str:
        if not _VALID_NAME.match(workspace):
            raise ValueError(f"unsafe workspace name for schema: {workspace!r}")
        # Replace dashes — Postgres unquoted identifiers don't accept '-'.
        safe = workspace.replace("-", "_")
        return f"{self.schema_prefix}{safe}"


async def _connect(config: PostgresConfig) -> asyncpg.Connection:
    return await asyncpg.connect(
        host=config.host,
        port=config.port,
        user=config.user,
        password=config.password,
        database=config.database,
    )


async def bootstrap_database(config: PostgresConfig) -> None:
    """Verify reachability and ensure pgvector + AGE extensions are installed.

    Called once on app startup. Failing fast here surfaces a misconfigured
    DATABASE early instead of at the first request. AGE creation runs even
    when the Docker init script already provisioned it — `IF NOT EXISTS`
    keeps it idempotent across pre-existing volumes.
    """
    conn = await _connect(config)
    try:
        await conn.execute('CREATE EXTENSION IF NOT EXISTS "vector"')
        # AGE pulls in `ag_catalog` and the `agtype` type. CASCADE is
        # required because AGE depends on `plpgsql`, which is preinstalled
        # on stock images but not on every minimal build.
        await conn.execute('CREATE EXTENSION IF NOT EXISTS "age" CASCADE')
        # Make `ag_catalog` reachable from any session that connects to
        # this database without an explicit search_path override. LightRAG
        # also sets search_path per graph call, so this is belt-and-braces
        # — but it lets `psql` users run `cypher(...)` without prep.
        await conn.execute(
            f'ALTER DATABASE "{config.database}" '
            'SET search_path = ag_catalog, "$user", public'
        )
        version = await conn.fetchval("SELECT version()")
        logger.info(
            "Postgres reachable: %s", version.split(",")[0] if version else "unknown"
        )
    finally:
        await conn.close()


async def ensure_workspace_schema(config: PostgresConfig, workspace: str) -> str:
    """Create `<prefix><workspace>` if missing. Returns the schema name."""
    schema = config.schema_for(workspace)
    conn = await _connect(config)
    try:
        await conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
        logger.info("Ensured Postgres schema %s for workspace %s", schema, workspace)
    finally:
        await conn.close()
    return schema


async def drop_workspace_schema(config: PostgresConfig, workspace: str) -> None:
    schema = config.schema_for(workspace)
    conn = await _connect(config)
    try:
        await conn.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        logger.warning("Dropped Postgres schema %s for workspace %s", schema, workspace)
    finally:
        await conn.close()


def _graph_name_for(workspace: str) -> str:
    """LightRAG's `PGGraphStorage` names the graph `<workspace>_chunk_entity_relation`."""
    return f"{workspace}_chunk_entity_relation"


async def drop_workspace_graph(config: PostgresConfig, workspace: str) -> None:
    """Drop the AGE graph + its label tables (idempotent, IF EXISTS)."""
    graph_name = _graph_name_for(workspace)
    conn = await _connect(config)
    try:
        # AGE's `drop_graph(name, cascade)` errors out when the graph doesn't
        # exist — gate it on a catalog lookup so cleanup-before-create stays
        # idempotent. `ag_catalog.ag_graph` is the AGE-side registry.
        exists = await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM ag_catalog.ag_graph WHERE name = $1)",
            graph_name,
        )
        if not exists:
            return
        await conn.execute(f"SELECT drop_graph('{graph_name}', true)")
        logger.warning("Dropped AGE graph %s for workspace %s", graph_name, workspace)
    finally:
        await conn.close()


async def has_workspace_artifacts(config: PostgresConfig, workspace: str) -> bool:
    """True if any Postgres-side leftover exists for this workspace
    (schema or AGE graph). Used to detect orphan state before re-creating."""
    schema = config.schema_for(workspace)
    graph_name = _graph_name_for(workspace)
    conn = await _connect(config)
    try:
        schema_present = await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM information_schema.schemata "
            "WHERE schema_name = $1)",
            schema,
        )
        graph_present = await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM ag_catalog.ag_graph WHERE name = $1)",
            graph_name,
        )
        return bool(schema_present or graph_present)
    finally:
        await conn.close()


__all__ = [
    "PostgresConfig",
    "bootstrap_database",
    "ensure_workspace_schema",
    "drop_workspace_schema",
    "drop_workspace_graph",
    "has_workspace_artifacts",
]
