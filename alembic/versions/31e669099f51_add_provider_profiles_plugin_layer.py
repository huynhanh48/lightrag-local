"""add provider profiles plugin layer

Revision ID: 31e669099f51
Revises: d67011e5311f
Create Date: 2026-05-07 14:36:25.537193

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "31e669099f51"
down_revision: Union[str, Sequence[str], None] = "d67011e5311f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "provider_profiles",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column(
            "config",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("secret_ref", sa.String(length=255), nullable=True),
        sa.Column(
            "enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_provider_profiles_name"),
        "provider_profiles",
        ["name"],
        unique=True,
    )

    op.add_column(
        "api_keys", sa.Column("default_llm_provider_id", sa.UUID(), nullable=True)
    )
    op.add_column(
        "api_keys",
        sa.Column("default_embedding_provider_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_api_keys_default_llm_provider",
        "api_keys",
        "provider_profiles",
        ["default_llm_provider_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_api_keys_default_embedding_provider",
        "api_keys",
        "provider_profiles",
        ["default_embedding_provider_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # `workspaces` is currently empty (the previous migration only just
    # created it). Adding NOT-NULL FK columns without a default is safe.
    op.add_column(
        "workspaces", sa.Column("bound_llm_provider_id", sa.UUID(), nullable=False)
    )
    op.add_column(
        "workspaces",
        sa.Column("bound_embedding_provider_id", sa.UUID(), nullable=False),
    )
    op.create_foreign_key(
        "fk_workspaces_bound_llm_provider",
        "workspaces",
        "provider_profiles",
        ["bound_llm_provider_id"],
        ["id"],
    )
    op.create_foreign_key(
        "fk_workspaces_bound_embedding_provider",
        "workspaces",
        "provider_profiles",
        ["bound_embedding_provider_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_workspaces_bound_embedding_provider", "workspaces", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_workspaces_bound_llm_provider", "workspaces", type_="foreignkey"
    )
    op.drop_column("workspaces", "bound_embedding_provider_id")
    op.drop_column("workspaces", "bound_llm_provider_id")
    op.drop_constraint(
        "fk_api_keys_default_embedding_provider", "api_keys", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_api_keys_default_llm_provider", "api_keys", type_="foreignkey"
    )
    op.drop_column("api_keys", "default_embedding_provider_id")
    op.drop_column("api_keys", "default_llm_provider_id")
    op.drop_index(op.f("ix_provider_profiles_name"), table_name="provider_profiles")
    op.drop_table("provider_profiles")
