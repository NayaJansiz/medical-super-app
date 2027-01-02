"""Create assistant_record_access: who lets the assistant use their record.

Revision ID: 20270101_0014
Revises: 20261228_0013
Create Date: 2027-01-01
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20270101_0014"
down_revision: str | None = "20261228_0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "assistant_record_access",
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_profiles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "allowed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("assistant_record_access")
