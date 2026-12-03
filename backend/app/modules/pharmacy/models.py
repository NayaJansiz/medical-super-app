import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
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


class Verification(StrEnum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"


class Severity(StrEnum):
    NONE = "none"
    MINOR = "minor"
    MODERATE = "moderate"
    SEVERE = "severe"


# Stored rules never have severity "none": no rule means none was found.
STORED_SEVERITIES = (Severity.MINOR, Severity.MODERATE, Severity.SEVERE)
_VERIFICATION_CHECK = "verification_status IN ('verified', 'unverified')"
_SEVERITY_CHECK = "severity IN ({})".format(
    ", ".join(f"'{s.value}'" for s in STORED_SEVERITIES)
)


class Drug(Base):
    __tablename__ = "drugs"
    __table_args__ = (
        CheckConstraint(_VERIFICATION_CHECK, name="ck_drugs_verification"),
        UniqueConstraint("brand", "strength", name="uq_drugs_brand_strength"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    brand: Mapped[str] = mapped_column(String(120), index=True)
    # Always stored trimmed and lower-case so that equality means "same ingredient".
    active_ingredient: Mapped[str] = mapped_column(String(120), index=True)
    strength: Mapped[str] = mapped_column(String(40))
    form: Mapped[str] = mapped_column(String(40))
    manufacturer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    indications: Mapped[str | None] = mapped_column(Text, nullable=True)
    contraindications: Mapped[str | None] = mapped_column(Text, nullable=True)
    dose_guidance: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(200))
    verification_status: Mapped[str] = mapped_column(
        String(16), default=Verification.UNVERIFIED.value
    )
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


class InteractionRule(Base):
    """One rule per ingredient pair. Stored once, with ingredient_a < ingredient_b,
    and applied in both directions."""

    __tablename__ = "interaction_rules"
    __table_args__ = (
        CheckConstraint(_SEVERITY_CHECK, name="ck_interaction_rules_severity"),
        CheckConstraint(_VERIFICATION_CHECK, name="ck_interaction_rules_verification"),
        CheckConstraint(
            "ingredient_a < ingredient_b", name="ck_interaction_rules_pair_order"
        ),
        UniqueConstraint(
            "ingredient_a", "ingredient_b", name="uq_interaction_rules_pair"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ingredient_a: Mapped[str] = mapped_column(String(120), index=True)
    ingredient_b: Mapped[str] = mapped_column(String(120), index=True)
    severity: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(200))
    verification_status: Mapped[str] = mapped_column(
        String(16), default=Verification.UNVERIFIED.value
    )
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
