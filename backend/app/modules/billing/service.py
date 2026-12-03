"""Invoices and the payments ledger. No HTTP here.

Who can do what:
    issue   doctor   a completed appointment of theirs, once -> issued
    pay     doctor   issued -> paid (cash); adds one ledger row
    read    the patient and the doctor on the invoice
"""

import uuid
from typing import Literal, cast

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import as_utc, utcnow
from app.modules.audit import service as audit
from app.modules.audit.models import Outcome
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.billing.models import Invoice, InvoiceStatus, Payment
from app.modules.billing.schemas import InvoiceCreate, InvoiceOut, PaymentOut
from app.modules.care.models import Appointment, AppointmentStatus, DoctorProfile
from app.modules.care.service import get_profile_by_user as get_doctor_profile
from app.modules.records.models import PatientProfile
from app.modules.records.service import get_profile_by_user as get_patient_profile

NOT_FOUND = AppError(404, "NOT_FOUND", "Invoice not found.")
INVOICE_EXISTS = AppError(
    409, "INVOICE_EXISTS", "This appointment already has an invoice."
)
ALREADY_PAID = AppError(409, "ALREADY_PAID", "This invoice is already paid.")


def _parties(db: Session, actor: User) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    """(patient_profile_id, doctor_profile_id) this actor may act as."""
    if actor.role == Role.PATIENT.value:
        patient = get_patient_profile(db, actor.id)
        return (patient.id if patient else None, None)
    if actor.role == Role.DOCTOR.value:
        doctor = get_doctor_profile(db, actor.id)
        return (None, doctor.id if doctor else None)
    return (None, None)


def _is_party(
    invoice: Invoice, patient_id: uuid.UUID | None, doctor_id: uuid.UUID | None
) -> bool:
    return (patient_id is not None and invoice.patient_id == patient_id) or (
        doctor_id is not None and invoice.doctor_id == doctor_id
    )


def _out(db: Session, invoice: Invoice) -> InvoiceOut:
    doctor_user = db.scalar(
        select(User)
        .join(DoctorProfile, DoctorProfile.user_id == User.id)
        .where(DoctorProfile.id == invoice.doctor_id)
    )
    patient_user = db.scalar(
        select(User)
        .join(PatientProfile, PatientProfile.user_id == User.id)
        .where(PatientProfile.id == invoice.patient_id)
    )
    return InvoiceOut(
        id=invoice.id,
        appointment_id=invoice.appointment_id,
        status=cast(Literal["issued", "paid"], invoice.status),
        amount=invoice.amount,
        currency=invoice.currency,
        description=invoice.description,
        doctor_name=doctor_user.full_name if doctor_user else None,
        patient_name=patient_user.full_name if patient_user else None,
        issued_at=as_utc(invoice.created_at),
        paid_at=as_utc(invoice.paid_at) if invoice.paid_at else None,
    )


def _deny(
    db: Session,
    actor: User,
    action: str,
    resource_type: str,
    resource_id: uuid.UUID,
    patient_id: uuid.UUID | None,
) -> AppError:
    """Audit the refused attempt, then return the error to raise."""
    audit.log(
        db,
        actor_id=actor.id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        outcome=Outcome.DENIED,
    )
    db.commit()
    return NOT_FOUND


def _load_for_party(
    db: Session, actor: User, invoice_id: uuid.UUID, action: str
) -> Invoice:
    invoice = db.get(Invoice, invoice_id)
    patient_id, doctor_id = _parties(db, actor)
    if invoice is None or not _is_party(invoice, patient_id, doctor_id):
        raise _deny(
            db,
            actor,
            action,
            "invoice",
            invoice_id,
            invoice.patient_id if invoice else None,
        )
    return invoice


def create_invoice(db: Session, doctor: User, payload: InvoiceCreate) -> InvoiceOut:
    _, doctor_id = _parties(db, doctor)
    appointment = db.get(Appointment, payload.appointment_id)
    if appointment is None or doctor_id is None or appointment.doctor_id != doctor_id:
        raise _deny(
            db,
            doctor,
            "invoice.create",
            "appointment",
            payload.appointment_id,
            appointment.patient_id if appointment else None,
        )
    if appointment.status != AppointmentStatus.COMPLETED.value:
        raise AppError(
            409,
            "APPOINTMENT_NOT_COMPLETED",
            "Only a completed appointment can be invoiced.",
        )
    exists = db.scalar(
        select(Invoice.id).where(Invoice.appointment_id == appointment.id)
    )
    if exists is not None:
        raise INVOICE_EXISTS
    invoice = Invoice(
        appointment_id=appointment.id,
        patient_id=appointment.patient_id,
        doctor_id=appointment.doctor_id,
        amount=payload.amount,
        currency=payload.currency,
        description=payload.description or None,
        status=InvoiceStatus.ISSUED.value,
    )
    db.add(invoice)
    try:
        db.flush()
        audit.log(
            db,
            actor_id=doctor.id,
            action="invoice.create",
            resource_type="invoice",
            resource_id=invoice.id,
            patient_id=appointment.patient_id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise INVOICE_EXISTS from None
    db.refresh(invoice)
    return _out(db, invoice)


def list_invoices(
    db: Session, actor: User, status: str | None = None
) -> list[InvoiceOut]:
    """Patients see their own invoices; doctors see the ones they issued."""
    patient_id, doctor_id = _parties(db, actor)
    stmt = select(Invoice).order_by(Invoice.created_at.desc(), Invoice.id).limit(200)
    if patient_id is not None:
        stmt = stmt.where(Invoice.patient_id == patient_id)
    elif doctor_id is not None:
        stmt = stmt.where(Invoice.doctor_id == doctor_id)
    else:
        stmt = stmt.where(Invoice.id.is_(None))  # no profile yet: nothing to show
    if status is not None:
        stmt = stmt.where(Invoice.status == status)
    results = [_out(db, invoice) for invoice in db.scalars(stmt).all()]
    audit.log(
        db,
        actor_id=actor.id,
        action="invoice.list",
        resource_type="invoice",
        patient_id=patient_id,
        detail=f"count={len(results)}",
    )
    db.commit()
    return results


def get_invoice(db: Session, actor: User, invoice_id: uuid.UUID) -> InvoiceOut:
    invoice = _load_for_party(db, actor, invoice_id, "invoice.read")
    audit.log(
        db,
        actor_id=actor.id,
        action="invoice.read",
        resource_type="invoice",
        resource_id=invoice.id,
        patient_id=invoice.patient_id,
    )
    db.commit()  # the audit row is saved before any data is returned
    return _out(db, invoice)


def pay_invoice(db: Session, doctor: User, invoice_id: uuid.UUID) -> InvoiceOut:
    """Record a cash payment for the full amount. Only the issuing doctor."""
    invoice = _load_for_party(db, doctor, invoice_id, "invoice.pay")
    if invoice.status != InvoiceStatus.ISSUED.value:
        raise ALREADY_PAID
    invoice.status = InvoiceStatus.PAID.value
    invoice.paid_at = utcnow()
    db.add(
        Payment(
            invoice_id=invoice.id,
            amount=invoice.amount,
            currency=invoice.currency,
            method="cash",
            recorded_by_id=doctor.id,
        )
    )
    try:
        db.flush()
        audit.log(
            db,
            actor_id=doctor.id,
            action="invoice.pay",
            resource_type="invoice",
            resource_id=invoice.id,
            patient_id=invoice.patient_id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ALREADY_PAID from None
    db.refresh(invoice)
    return _out(db, invoice)


def list_payments(db: Session, doctor: User) -> list[PaymentOut]:
    """The ledger rows for invoices this doctor issued."""
    _, doctor_id = _parties(db, doctor)
    if doctor_id is None:
        return []
    rows = db.scalars(
        select(Payment)
        .join(Invoice, Invoice.id == Payment.invoice_id)
        .where(Invoice.doctor_id == doctor_id)
        .order_by(Payment.created_at.desc(), Payment.id)
        .limit(200)
    ).all()
    audit.log(
        db,
        actor_id=doctor.id,
        action="payment.list",
        resource_type="payment",
        detail=f"count={len(rows)}",
    )
    db.commit()
    return [
        PaymentOut(
            id=row.id,
            invoice_id=row.invoice_id,
            amount=row.amount,
            currency=row.currency,
            method=row.method,
            created_at=as_utc(row.created_at),
        )
        for row in rows
    ]
