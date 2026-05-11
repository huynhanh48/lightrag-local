"""Alembic env — async SQLAlchemy via asyncpg."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.db.database import Base, _build_dsn
from app.core.config import get_settings

# Touch the models package so every mapping is registered against `Base`.
import app.models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

config.set_main_option("sqlalchemy.url", _build_dsn(get_settings()))


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _only_app_tables(obj, name, type_, reflected, compare_to):  # noqa: ANN001
    # Skip Apache AGE catalog tables when autogenerating — they live in
    # `ag_catalog` and must not be added to `Base.metadata`-driven diffs.
    if type_ == "table" and getattr(obj, "schema", None) == "ag_catalog":
        return False
    return True


def do_run_migrations(connection: Connection) -> None:
    # Pin to `public` so app tables don't accidentally land in `ag_catalog`
    # (database-level search_path puts AGE first; without this every
    # CREATE TABLE without an explicit schema goes into the AGE catalog).
    connection.exec_driver_sql("SET search_path TO public")
    # `include_object` is only needed during autogenerate to filter the
    # diff against `ag_catalog`. Past async runs hung when it was applied
    # to the upgrade path, so gate it by mode.
    configure_kwargs: dict = {
        "connection": connection,
        "target_metadata": target_metadata,
        "include_schemas": False,
    }
    if context.config.cmd_opts and getattr(
        context.config.cmd_opts, "autogenerate", False
    ):
        configure_kwargs["include_object"] = _only_app_tables
    context.configure(**configure_kwargs)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
        await connection.commit()
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
