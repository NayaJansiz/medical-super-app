"""Create lab_tests, reference_ranges and lab_results tables.

Revision ID: 20261203_0009
Revises: 20261203_0008
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261203_0009"
down_revision: str | None = "20261203_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

VERIFICATION_CHECK = "verification_status IN ('verified', 'unverified')"


def _timestamps() -> list[sa.Column[sa.DateTime]]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "lab_tests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(20), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("source", sa.String(200), nullable=False),
        sa.Column("verification_status", sa.String(16), nullable=False),
        sa.Column(
            "is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        *_timestamps(),
        sa.CheckConstraint(VERIFICATION_CHECK, name="ck_lab_tests_verification"),
    )

    op.create_table(
        "reference_ranges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "test_id",
            sa.Uuid(),
            sa.ForeignKey("lab_tests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sex", sa.String(8), nullable=False),
        sa.Column("age_min_years", sa.Integer(), nullable=False),
        sa.Column("age_max_years", sa.Integer(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("critical_low", sa.Float(), nullable=True),
        sa.Column("critical_high", sa.Float(), nullable=True),
        sa.Column("source", sa.String(200), nullable=False),
        sa.Column("verification_status", sa.String(16), nullable=False),
        sa.Column(
            "is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        *_timestamps(),
        sa.CheckConstraint(VERIFICATION_CHECK, name="ck_reference_ranges_verification"),
        sa.CheckConstraint(
            "sex IN ('male', 'female', 'any')", name="ck_reference_ranges_sex"
        ),
        sa.CheckConstraint(
            "age_min_years >= 0 AND age_max_years >= age_min_years",
            name="ck_reference_ranges_age",
        ),
        sa.CheckConstraint("low < high", name="ck_reference_ranges_bounds"),
        sa.UniqueConstraint(
            "test_id",
            "sex",
            "age_min_years",
            "age_max_years",
            name="uq_reference_ranges_band",
        ),
    )
    op.create_index("ix_reference_ranges_test_id", "reference_ranges", ["test_id"])

    op.create_table(
        "lab_results",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_id",
            sa.Uuid(),
            sa.ForeignKey("lab_tests.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("sex", sa.String(8), nullable=False),
        sa.Column("age_years", sa.Integer(), nullable=False),
        sa.Column("taken_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("flag", sa.String(16), nullable=False),
        sa.Column("reference_low", sa.Float(), nullable=True),
        sa.Column("reference_high", sa.Float(), nullable=True),
        sa.Column("range_source", sa.String(200), nullable=True),
        sa.Column("range_verification", sa.String(16), nullable=False),
        sa.Column(
            "entered_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "confirmed_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        *_timestamps(),
        sa.CheckConstraint(
            "flag IN ('low', 'normal', 'high', 'critical_low', 'critical_high',"
            " 'unknown')",
            name="ck_lab_results_flag",
        ),
        sa.CheckConstraint("sex IN ('male', 'female')", name="ck_lab_results_sex"),
    )
    op.create_index("ix_lab_results_patient_id", "lab_results", ["patient_id"])
    op.create_index("ix_lab_results_test_id", "lab_results", ["test_id"])
    op.create_index("ix_lab_results_entered_by", "lab_results", ["entered_by"])


def downgrade() -> None:
    op.drop_index("ix_lab_results_entered_by", table_name="lab_results")
    op.drop_index("ix_lab_results_test_id", table_name="lab_results")
    op.drop_index("ix_lab_results_patient_id", table_name="lab_results")
    op.drop_table("lab_results")
    op.drop_index("ix_reference_ranges_test_id", table_name="reference_ranges")
    op.drop_table("reference_ranges")
    op.drop_table("lab_tests")
