import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Uuid,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import utcnow
from app.db.base import Base


class Kind(StrEnum):
    BLOOD_PRESSURE = "blood_pressure"  # mmHg
    BLOOD_SUGAR = "blood_sugar"  # mg/dL
    WEIGHT = "weight"  # kg


_KIND_CHECK = "kind IN ({})".format(", ".join(f"'{k.value}'" for k in Kind))


class Reading(Base):
    """Something the patient measured at home and typed in."""

    __tablename__ = "readings"
    __table_args__ = (
        CheckConstraint(_KIND_CHECK, name="ck_readings_kind"),
        CheckConstraint(
            "(kind = 'blood_pressure') = (diastolic IS NOT NULL)",
            name="ck_readings_diastolic",
        ),
        Index("ix_readings_patient_id_measured_at", "patient_id", "measured_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("patient_profiles.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(32))
    # For blood pressure this is the upper number.
    value: Mapped[float] = mapped_column(Float)
    diastolic: Mapped[float | None] = mapped_column(Float, nullable=True)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )
