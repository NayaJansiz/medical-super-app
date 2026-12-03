"""Create education tables: courses, lectures, tags, questions, quiz attempts.

Revision ID: 20261203_0010
Revises: 20261203_0009
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261203_0010"
down_revision: str | None = "20261203_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _id() -> sa.Column[sa.Uuid]:
    return sa.Column("id", sa.Uuid(), primary_key=True)


def _fk(name: str, target: str) -> sa.Column[sa.Uuid]:
    return sa.Column(
        name,
        sa.Uuid(),
        sa.ForeignKey(target, ondelete="CASCADE"),
        nullable=False,
    )


def _synthetic() -> sa.Column[sa.Boolean]:
    return sa.Column(
        "is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()
    )


def _timestamps() -> list[sa.Column[sa.DateTime]]:
    return [
        sa.Column(
            name,
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )
        for name in ("created_at", "updated_at")
    ]


INDEXES = (
    ("lectures", "course_id"),
    ("questions", "course_id"),
    ("question_tags", "question_id"),
    ("question_tags", "tag_id"),
    ("quiz_attempts", "user_id"),
    ("quiz_attempts", "course_id"),
)


def upgrade() -> None:
    op.create_table(
        "courses",
        _id(),
        sa.Column("title", sa.String(120), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False),
        _synthetic(),
        *_timestamps(),
    )
    op.create_table(
        "lectures",
        _id(),
        _fk("course_id", "courses.id"),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source", sa.String(200), nullable=False),
        _synthetic(),
        *_timestamps(),
        sa.UniqueConstraint("course_id", "position", name="uq_lectures_position"),
    )
    op.create_table(
        "tags",
        _id(),
        sa.Column("name", sa.String(40), nullable=False, unique=True),
        _synthetic(),
        *_timestamps(),
    )
    op.create_table(
        "questions",
        _id(),
        _fk("course_id", "courses.id"),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("source", sa.String(200), nullable=False),
        sa.Column("difficulty", sa.Integer(), nullable=False),
        sa.Column("review_status", sa.String(16), nullable=False),
        _synthetic(),
        *_timestamps(),
        sa.CheckConstraint(
            "review_status IN ('draft', 'reviewed', 'published')",
            name="ck_questions_review_status",
        ),
        sa.CheckConstraint(
            "difficulty BETWEEN 1 AND 3", name="ck_questions_difficulty"
        ),
        sa.CheckConstraint("correct_index >= 0", name="ck_questions_correct_index"),
    )
    op.create_table(
        "question_tags",
        _id(),
        _fk("question_id", "questions.id"),
        _fk("tag_id", "tags.id"),
        *_timestamps(),
        sa.UniqueConstraint("question_id", "tag_id", name="uq_question_tags_pair"),
    )
    op.create_table(
        "quiz_attempts",
        _id(),
        _fk("user_id", "users.id"),
        _fk("course_id", "courses.id"),
        sa.Column("question_ids", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("answers", sa.JSON(), nullable=True),
        _synthetic(),
        *_timestamps(),
    )
    for table, column in INDEXES:
        op.create_index(f"ix_{table}_{column}", table, [column])


def downgrade() -> None:
    for table, column in reversed(INDEXES):
        op.drop_index(f"ix_{table}_{column}", table_name=table)
    for table in (
        "quiz_attempts",
        "question_tags",
        "questions",
        "tags",
        "lectures",
        "courses",
    ):
        op.drop_table(table)
