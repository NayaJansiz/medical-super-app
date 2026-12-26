from datetime import date

from sqlalchemy import Date, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AssistantUsage(Base):
    """Questions sent to an AI model per day (UTC). Never what was asked."""

    __tablename__ = "assistant_usage"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    # A user's id, or "app" for everyone together.
    scope: Mapped[str] = mapped_column(String(36), primary_key=True)
    questions: Mapped[int] = mapped_column(Integer)
