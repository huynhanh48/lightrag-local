"""drop provider_profiles, replace provider_id with kind

Revision ID: a1b2c3d4e5f6
Revises: 31e669099f51
Create Date: 2026-05-08 09:30:00.000000

Refactor: provider profiles removed in favor of two hard-coded backends
(`azure`, `ollama`) configured via env vars. `*_provider_id` FK columns on
`api_keys` and `workspaces` are replaced with `*_kind` string columns. The
`provider_profiles` table is dropped.

Destructive: any existing rows in `provider_profiles` and any FK pointing at
them are lost. The dev DB had a single test profile; production has not yet
been seeded.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "31e669099f51"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- workspaces: provider_id FK columns → kind string columns ---
    with op.batch_alter_table("workspaces") as batch:
        batch.drop_constraint("fk_workspaces_bound_llm_provider", type_="foreignkey")
        batch.drop_constraint(
            "fk_workspaces_bound_embedding_provider", type_="foreignkey"
        )
        batch.drop_column("bound_llm_provider_id")
        batch.drop_column("bound_embedding_provider_id")
        batch.add_column(
            sa.Column("bound_llm_kind", sa.String(length=16), nullable=False)
        )
        batch.add_column(
            sa.Column("bound_embedding_kind", sa.String(length=16), nullable=False)
        )

    # --- api_keys: provider_id FK columns → kind string columns ---
    with op.batch_alter_table("api_keys") as batch:
        batch.drop_constraint("fk_api_keys_default_llm_provider", type_="foreignkey")
        batch.drop_constraint(
            "fk_api_keys_default_embedding_provider", type_="foreignkey"
        )
        batch.drop_column("default_llm_provider_id")
        batch.drop_column("default_embedding_provider_id")
        batch.add_column(
            sa.Column("default_llm_kind", sa.String(length=16), nullable=True)
        )
        batch.add_column(
            sa.Column("default_embedding_kind", sa.String(length=16), nullable=True)
        )

    # --- drop provider_profiles entirely ---
    # IF EXISTS: an earlier dev DB may have already had it removed manually,
    # and `ag_catalog.provider_profiles` (Apache AGE) is a separate table.
    op.execute("DROP TABLE IF EXISTS public.provider_profiles CASCADE")


def downgrade() -> None:
    op.create_table(
        "provider_profiles",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column(
            "config",
            sa.dialects.postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("secret_ref", sa.String(length=255), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(
        "ix_provider_profiles_name", "provider_profiles", ["name"], unique=True
    )

    with op.batch_alter_table("api_keys") as batch:
        batch.drop_column("default_llm_kind")
        batch.drop_column("default_embedding_kind")
        batch.add_column(
            sa.Column(
                "default_llm_provider_id",
                sa.dialects.postgresql.UUID(as_uuid=True),
                nullable=True,
            )
        )
        batch.add_column(
            sa.Column(
                "default_embedding_provider_id",
                sa.dialects.postgresql.UUID(as_uuid=True),
                nullable=True,
            )
        )
        batch.create_foreign_key(
            "api_keys_default_llm_provider_id_fkey",
            "provider_profiles",
            ["default_llm_provider_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_foreign_key(
            "api_keys_default_embedding_provider_id_fkey",
            "provider_profiles",
            ["default_embedding_provider_id"],
            ["id"],
            ondelete="SET NULL",
        )

    with op.batch_alter_table("workspaces") as batch:
        batch.drop_column("bound_llm_kind")
        batch.drop_column("bound_embedding_kind")
        batch.add_column(
            sa.Column(
                "bound_llm_provider_id",
                sa.dialects.postgresql.UUID(as_uuid=True),
                nullable=False,
            )
        )
        batch.add_column(
            sa.Column(
                "bound_embedding_provider_id",
                sa.dialects.postgresql.UUID(as_uuid=True),
                nullable=False,
            )
        )
        batch.create_foreign_key(
            "workspaces_bound_llm_provider_id_fkey",
            "provider_profiles",
            ["bound_llm_provider_id"],
            ["id"],
        )
        batch.create_foreign_key(
            "workspaces_bound_embedding_provider_id_fkey",
            "provider_profiles",
            ["bound_embedding_provider_id"],
            ["id"],
        )
