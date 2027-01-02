import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import utcnow
from app.db.base import Base


class AssistantUsage(Base):
    """Questions sent to an AI model per day (UTC). Never what was asked."""

    __tablename__ = "assistant_usage"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    # A user's id, or "app" for everyone together.
    scope: Mapped[str] = mapped_column(String(36), primary_key=True)
    questions: Mapped[int] = mapped_column(Integer)


class AssistantRecordAccess(Base):
    """A row means that this patient lets the assistant use their record."""

    __tablename__ = "assistant_record_access"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("patient_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    allowed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
