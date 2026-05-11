"""add api key model defaults and workspaces table

Revision ID: d67011e5311f
Revises: e77d43457f2c
Create Date: 2026-05-07 13:46:24.222549

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d67011e5311f"
down_revision: Union[str, Sequence[str], None] = "e77d43457f2c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workspaces",
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("bound_llm_model", sa.String(length=255), nullable=False),
        sa.Column("bound_embedding_model", sa.String(length=255), nullable=False),
        sa.Column("embedding_dim", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by_api_key_id", sa.UUID(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by_api_key_id"], ["api_keys.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("name"),
    )
    op.add_column(
        "api_keys",
        sa.Column("default_llm_model", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "api_keys",
        sa.Column("default_embedding_model", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("api_keys", "default_embedding_model")
    op.drop_column("api_keys", "default_llm_model")
    op.drop_table("workspaces")
