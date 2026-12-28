import uuid
from datetime import datetime, timedelta
from typing import Self

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from app.core.timeutil import utcnow
from app.modules.readings.flags import Flag
from app.modules.readings.models import Kind

MAX_AGE_DAYS = 365
# Phones do not all agree on the time.
CLOCK_SLACK = timedelta(minutes=10)

# Outside these it is a typing mistake, not a measurement.
POSSIBLE: dict[Kind, tuple[float, float]] = {
    Kind.BLOOD_PRESSURE: (50, 300),
    Kind.BLOOD_SUGAR: (20, 1000),
    Kind.WEIGHT: (1, 400),
}
POSSIBLE_DIASTOLIC = (20, 200)


class ReadingCreate(BaseModel):
    """Blood pressure in mmHg, blood sugar in mg/dL, weight in kg."""

    kind: Kind
    value: float = Field(allow_inf_nan=False)
    diastolic: float | None = Field(default=None, allow_inf_nan=False)
    measured_at: AwareDatetime

    @field_validator("value", "diastolic")
    @classmethod
    def _one_decimal(cls, value: float | None) -> float | None:
        return None if value is None else round(value, 1)

    @field_validator("measured_at")
    @classmethod
    def _check_time(cls, value: datetime) -> datetime:
        now = utcnow()
        if value > now + CLOCK_SLACK:
            raise ValueError("measured_at must not be in the future")
        if value < now - timedelta(days=MAX_AGE_DAYS):
            raise ValueError(f"measured_at must be within {MAX_AGE_DAYS} days")
        return value

    @model_validator(mode="after")
    def _check_values(self) -> Self:
        low, high = POSSIBLE[self.kind]
        if not low <= self.value <= high:
            raise ValueError(f"value must be from {low} to {high}")
        if self.kind is not Kind.BLOOD_PRESSURE:
            if self.diastolic is not None:
                raise ValueError("diastolic is only for blood pressure")
            return self
        low, high = POSSIBLE_DIASTOLIC
        if self.diastolic is None or not low <= self.diastolic <= high:
            raise ValueError(f"diastolic must be from {low} to {high}")
        if self.diastolic >= self.value:
            raise ValueError("diastolic must be lower than value")
        return self


class ReadingOut(BaseModel):
    id: uuid.UUID
    kind: Kind
    value: float
    diastolic: float | None
    measured_at: datetime
    # None does not mean normal, only that no fixed rule matched.
    flag: Flag | None


class PatientReadingsOut(BaseModel):
    patient_name: str | None
    readings: list[ReadingOut]


class AttentionOut(BaseModel):
    patient_id: uuid.UUID
    patient_name: str | None
    # Only the ones that need attention, newest first.
    readings: list[ReadingOut]
