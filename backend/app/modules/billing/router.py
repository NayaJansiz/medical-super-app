import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends

from app.modules.auth.deps import DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.billing import service
from app.modules.billing.schemas import InvoiceCreate, InvoiceOut, PaymentOut

router = APIRouter(prefix="/api/v1")

DoctorOnly = Annotated[User, Depends(require_roles(Role.DOCTOR))]
PatientOrDoctor = Annotated[User, Depends(require_roles(Role.PATIENT, Role.DOCTOR))]


@router.post("/invoices", response_model=InvoiceOut, status_code=201)
def issue_invoice(
    payload: InvoiceCreate, doctor: DoctorOnly, db: DbSession
) -> InvoiceOut:
    """Allowed: doctor, for their own completed appointment. One per appointment."""
    return service.create_invoice(db, doctor, payload)


@router.get("/invoices", response_model=list[InvoiceOut])
def my_invoices(
    user: PatientOrDoctor,
    db: DbSession,
    status: Literal["issued", "paid"] | None = None,
) -> list[InvoiceOut]:
    """Allowed: patient (invoices addressed to me) or doctor (invoices I issued)."""
    return service.list_invoices(db, user, status)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(
    invoice_id: uuid.UUID, user: PatientOrDoctor, db: DbSession
) -> InvoiceOut:
    """Allowed: the patient or the doctor on this invoice. Audited."""
    return service.get_invoice(db, user, invoice_id)


@router.post("/invoices/{invoice_id}/pay", response_model=InvoiceOut)
def pay_invoice(invoice_id: uuid.UUID, doctor: DoctorOnly, db: DbSession) -> InvoiceOut:
    """Allowed: the issuing doctor. Records a cash payment for the full amount."""
    return service.pay_invoice(db, doctor, invoice_id)


@router.get("/payments", response_model=list[PaymentOut])
def my_payments(doctor: DoctorOnly, db: DbSession) -> list[PaymentOut]:
    """Allowed: doctor. The payments ledger for invoices I issued."""
    return service.list_payments(db, doctor)
