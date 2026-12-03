import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import utcnow
from app.db.base import Base

SEXES = ("male", "female", "any")
FLAGS = ("low", "normal", "high", "critical_low", "critical_high", "unknown")
_VERIFICATION_CHECK = "verification_status IN ('verified', 'unverified')"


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


class LabTest(Base):
    __tablename__ = "lab_tests"
    __table_args__ = (
        CheckConstraint(_VERIFICATION_CHECK, name="ck_lab_tests_verification"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    unit: Mapped[str] = mapped_column(String(30))
    source: Mapped[str] = mapped_column(String(200))
    verification_status: Mapped[str] = mapped_column(String(16), default="unverified")
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class ReferenceRange(Base):
    """One row per test, sex and age band. Bounds are inclusive on the normal side:
    low <= value <= high is normal."""

    __tablename__ = "reference_ranges"
    __table_args__ = (
        CheckConstraint(_VERIFICATION_CHECK, name="ck_reference_ranges_verification"),
        CheckConstraint(
            "sex IN ('male', 'female', 'any')", name="ck_reference_ranges_sex"
        ),
        CheckConstraint(
            "age_min_years >= 0 AND age_max_years >= age_min_years",
            name="ck_reference_ranges_age",
        ),
        CheckConstraint("low < high", name="ck_reference_ranges_bounds"),
        UniqueConstraint(
            "test_id",
            "sex",
            "age_min_years",
            "age_max_years",
            name="uq_reference_ranges_band",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    test_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("lab_tests.id", ondelete="CASCADE"), index=True
    )
    sex: Mapped[str] = mapped_column(String(8))
    age_min_years: Mapped[int] = mapped_column(Integer)
    age_max_years: Mapped[int] = mapped_column(Integer)
    low: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    critical_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    critical_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(200))
    verification_status: Mapped[str] = mapped_column(String(16), default="unverified")
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class LabResult(Base):
    """patient_id = patient_profiles.id. The flag and the range used are stored
    with the result, so a later change to the ranges never rewrites history."""

    __tablename__ = "lab_results"
    __table_args__ = (
        CheckConstraint(
            "flag IN ('low', 'normal', 'high', 'critical_low', 'critical_high',"
            " 'unknown')",
            name="ck_lab_results_flag",
        ),
        CheckConstraint("sex IN ('male', 'female')", name="ck_lab_results_sex"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    test_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("lab_tests.id", ondelete="RESTRICT"), index=True
    )
    value: Mapped[float] = mapped_column(Float)
    sex: Mapped[str] = mapped_column(String(8))
    age_years: Mapped[int] = mapped_column(Integer)
    taken_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    flag: Mapped[str] = mapped_column(String(16))
    reference_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    range_source: Mapped[str | None] = mapped_column(String(200), nullable=True)
    range_verification: Mapped[str] = mapped_column(String(16), default="unverified")
    entered_by: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    confirmed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
