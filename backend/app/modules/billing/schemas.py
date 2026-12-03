import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StrictInt, StringConstraints

Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
MAX_AMOUNT = 1_000_000_000


class InvoiceCreate(BaseModel):
    appointment_id: uuid.UUID
    amount: StrictInt = Field(gt=0, le=MAX_AMOUNT)
    currency: Currency = "SYP"
    description: Description | None = None


class InvoiceOut(BaseModel):
    id: uuid.UUID
    appointment_id: uuid.UUID
    status: Literal["issued", "paid"]
    amount: int
    currency: str
    description: str | None
    doctor_name: str | None
    patient_name: str | None
    issued_at: datetime
    paid_at: datetime | None


class PaymentOut(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    amount: int
    currency: str
    method: str
    created_at: datetime
