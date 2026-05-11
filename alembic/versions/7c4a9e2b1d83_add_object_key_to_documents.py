"""add object_key to documents

Revision ID: 7c4a9e2b1d83
Revises: 51108f26269b
Create Date: 2026-05-11 13:30:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7c4a9e2b1d83"
down_revision: Union[str, Sequence[str], None] = "51108f26269b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("object_key", sa.String(length=1024), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("documents", "object_key")
