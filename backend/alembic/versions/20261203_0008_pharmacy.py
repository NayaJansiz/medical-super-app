"""Create drugs and interaction_rules tables.

Revision ID: 20261203_0008
Revises: 20261203_0007
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261203_0008"
down_revision: str | None = "20261203_0007"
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
        "drugs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("brand", sa.String(120), nullable=False),
        sa.Column("active_ingredient", sa.String(120), nullable=False),
        sa.Column("strength", sa.String(40), nullable=False),
        sa.Column("form", sa.String(40), nullable=False),
        sa.Column("manufacturer", sa.String(120), nullable=True),
        sa.Column("indications", sa.Text(), nullable=True),
        sa.Column("contraindications", sa.Text(), nullable=True),
        sa.Column("dose_guidance", sa.Text(), nullable=True),
        sa.Column("source", sa.String(200), nullable=False),
        sa.Column("verification_status", sa.String(16), nullable=False),
        sa.Column(
            "is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        *_timestamps(),
        sa.CheckConstraint(VERIFICATION_CHECK, name="ck_drugs_verification"),
        sa.UniqueConstraint("brand", "strength", name="uq_drugs_brand_strength"),
    )
    op.create_index("ix_drugs_brand", "drugs", ["brand"])
    op.create_index("ix_drugs_active_ingredient", "drugs", ["active_ingredient"])

    op.create_table(
        "interaction_rules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("ingredient_a", sa.String(120), nullable=False),
        sa.Column("ingredient_b", sa.String(120), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source", sa.String(200), nullable=False),
        sa.Column("verification_status", sa.String(16), nullable=False),
        sa.Column(
            "is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        *_timestamps(),
        sa.CheckConstraint(
            "severity IN ('minor', 'moderate', 'severe')",
            name="ck_interaction_rules_severity",
        ),
        sa.CheckConstraint(
            VERIFICATION_CHECK, name="ck_interaction_rules_verification"
        ),
        sa.CheckConstraint(
            "ingredient_a < ingredient_b", name="ck_interaction_rules_pair_order"
        ),
        sa.UniqueConstraint(
            "ingredient_a", "ingredient_b", name="uq_interaction_rules_pair"
        ),
    )
    op.create_index(
        "ix_interaction_rules_ingredient_a", "interaction_rules", ["ingredient_a"]
    )
    op.create_index(
        "ix_interaction_rules_ingredient_b", "interaction_rules", ["ingredient_b"]
    )


def downgrade() -> None:
    op.drop_index("ix_interaction_rules_ingredient_b", table_name="interaction_rules")
    op.drop_index("ix_interaction_rules_ingredient_a", table_name="interaction_rules")
    op.drop_table("interaction_rules")
    op.drop_index("ix_drugs_active_ingredient", table_name="drugs")
    op.drop_index("ix_drugs_brand", table_name="drugs")
    op.drop_table("drugs")
