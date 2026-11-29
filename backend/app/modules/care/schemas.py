import uuid
from datetime import datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, StringConstraints, model_validator

from app.core.timeutil import utcnow

MIN_SLOT_MINUTES = 15
MAX_SLOT_MINUTES = 120
MAX_DAYS_AHEAD = 90

Specialty = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)
]


class DoctorProfileUpdate(BaseModel):
    specialty: Specialty


class DoctorProfileOut(BaseModel):
    id: uuid.UUID
    full_name: str | None
    specialty: str


class DoctorListItem(BaseModel):
    id: uuid.UUID
    full_name: str | None
    specialty: str


class SlotCreate(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def _check_window(self) -> Self:
        now = utcnow()
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        length = self.ends_at - self.starts_at
        if (
            not timedelta(minutes=MIN_SLOT_MINUTES)
            <= length
            <= timedelta(minutes=MAX_SLOT_MINUTES)
        ):
            raise ValueError(
                f"a slot must last {MIN_SLOT_MINUTES} to {MAX_SLOT_MINUTES} minutes"
            )
        if self.starts_at <= now:
            raise ValueError("starts_at must be in the future")
        if self.starts_at > now + timedelta(days=MAX_DAYS_AHEAD):
            raise ValueError(f"starts_at must be within {MAX_DAYS_AHEAD} days")
        return self


class SlotOut(BaseModel):
    id: uuid.UUID
    doctor_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    is_booked: bool = False


class AppointmentCreate(BaseModel):
    slot_id: uuid.UUID


class AppointmentOut(BaseModel):
    id: uuid.UUID
    status: Literal["requested", "confirmed", "completed", "cancelled"]
    slot_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    doctor_id: uuid.UUID
    doctor_name: str | None
    specialty: str
    patient_name: str | None
    jitsi_url: str | None
    created_at: datetime
