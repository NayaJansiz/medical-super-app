"""Create assistant_usage: questions per day, per person and for the app.

Revision ID: 20261226_0011
Revises: 20261203_0010
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261226_0011"
down_revision: str | None = "20261203_0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "assistant_usage",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("scope", sa.String(36), primary_key=True),
        sa.Column("questions", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("assistant_usage")
