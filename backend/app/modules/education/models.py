import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import utcnow
from app.db.base import Base

REVIEW_STATUSES = ("draft", "reviewed", "published")


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


def _fk(target: str) -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, ForeignKey(target, ondelete="CASCADE"), index=True)


def _synthetic() -> Mapped[bool]:
    return mapped_column(Boolean, default=False, server_default=false())


def _created() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


def _updated() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[uuid.UUID] = _id()
    title: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text)
    is_synthetic: Mapped[bool] = _synthetic()
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Lecture(Base):
    __tablename__ = "lectures"
    __table_args__ = (
        UniqueConstraint("course_id", "position", name="uq_lectures_position"),
    )

    id: Mapped[uuid.UUID] = _id()
    course_id: Mapped[uuid.UUID] = _fk("courses.id")
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(160))
    content: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(200))
    is_synthetic: Mapped[bool] = _synthetic()
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(String(40), unique=True)
    is_synthetic: Mapped[bool] = _synthetic()
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('draft', 'reviewed', 'published')",
            name="ck_questions_review_status",
        ),
        CheckConstraint("difficulty BETWEEN 1 AND 3", name="ck_questions_difficulty"),
        CheckConstraint("correct_index >= 0", name="ck_questions_correct_index"),
    )

    id: Mapped[uuid.UUID] = _id()
    course_id: Mapped[uuid.UUID] = _fk("courses.id")
    text: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON)
    correct_index: Mapped[int] = mapped_column(Integer)
    explanation: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(200))
    difficulty: Mapped[int] = mapped_column(Integer)
    review_status: Mapped[str] = mapped_column(String(16), default="draft")
    is_synthetic: Mapped[bool] = _synthetic()
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class QuestionTag(Base):
    __tablename__ = "question_tags"
    __table_args__ = (
        UniqueConstraint("question_id", "tag_id", name="uq_question_tags_pair"),
    )

    id: Mapped[uuid.UUID] = _id()
    question_id: Mapped[uuid.UUID] = _fk("questions.id")
    tag_id: Mapped[uuid.UUID] = _fk("tags.id")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class QuizAttempt(Base):
    """question_ids is what was served, in order. answers and score stay empty
    until the one allowed submission."""

    __tablename__ = "quiz_attempts"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    course_id: Mapped[uuid.UUID] = _fk("courses.id")
    question_ids: Mapped[list[str]] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    answers: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    is_synthetic: Mapped[bool] = _synthetic()
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
