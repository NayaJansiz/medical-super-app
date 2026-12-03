import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Uuid,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import utcnow
from app.db.base import Base


class InvoiceStatus(StrEnum):
    ISSUED = "issued"
    PAID = "paid"


_STATUS_CHECK = "status IN ({})".format(
    ", ".join(f"'{s.value}'" for s in InvoiceStatus)
)


class Invoice(Base):
    """One invoice per completed appointment, issued by its doctor.

    amount is a whole number in the currency's main unit (no decimals).
    patient_id and doctor_id are profile ids, like appointments.
    """

    __tablename__ = "invoices"
    __table_args__ = (
        CheckConstraint(_STATUS_CHECK, name="ck_invoices_status"),
        CheckConstraint("amount > 0", name="ck_invoices_amount_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("appointments.id", ondelete="CASCADE"), unique=True, index=True
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("doctor_profiles.id", ondelete="CASCADE"), index=True
    )
    amount: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default=InvoiceStatus.ISSUED.value)
    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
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


class Payment(Base):
    """The payments ledger: one row per paid invoice. Rows are only ever added.

    The unique invoice_id is what stops an invoice being paid twice, even if two
    requests arrive at the same moment.
    """

    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("method IN ('cash')", name="ck_payments_method"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("invoices.id", ondelete="CASCADE"), unique=True, index=True
    )
    amount: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    method: Mapped[str] = mapped_column(String(16), default="cash")
    recorded_by_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
