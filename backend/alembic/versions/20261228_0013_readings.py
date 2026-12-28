"""Create readings: blood pressure, blood sugar and weight from home.

Revision ID: 20261228_0013
Revises: 20261228_0012
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261228_0013"
down_revision: str | None = "20261228_0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "readings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("diastolic", sa.Float(), nullable=True),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "is_synthetic", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN ('blood_pressure', 'blood_sugar', 'weight')",
            name="ck_readings_kind",
        ),
        sa.CheckConstraint(
            "(kind = 'blood_pressure') = (diastolic IS NOT NULL)",
            name="ck_readings_diastolic",
        ),
    )
    op.create_index(
        "ix_readings_patient_id_measured_at", "readings", ["patient_id", "measured_at"]
    )


def downgrade() -> None:
    op.drop_table("readings")
