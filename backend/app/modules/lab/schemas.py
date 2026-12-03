import uuid
from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from app.core.timeutil import as_utc, utcnow
from app.modules.auth.schemas import Email

NOTICE = (
    "Informational only, not medical advice. Reference ranges are not verified "
    "unless marked verified; ask a doctor to interpret any result."
)
FlagName = Literal["low", "normal", "high", "critical_low", "critical_high", "unknown"]
PatientSex = Literal["male", "female"]


class RangeOut(BaseModel):
    sex: str
    age_min_years: int
    age_max_years: int
    low: float
    high: float
    critical_low: float | None
    critical_high: float | None
    source: str
    verification_status: str


class LabTestOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    unit: str
    source: str
    verification_status: str
    ranges: list[RangeOut]
    notice: str = NOTICE


class TestRef(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    unit: str


class LabResultCreate(BaseModel):
    patient_email: Email
    test_id: uuid.UUID
    value: float = Field(ge=0, le=1_000_000, allow_inf_nan=False)
    sex: PatientSex
    age_years: int = Field(ge=0, le=120)
    taken_at: AwareDatetime

    @field_validator("taken_at")
    @classmethod
    def _not_future(cls, value: datetime) -> datetime:
        if as_utc(value) > utcnow():
            raise ValueError("taken_at cannot be in the future")
        return value


class LabResultOut(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    test: TestRef
    value: float
    unit: str
    flag: FlagName
    reference_low: float | None
    reference_high: float | None
    taken_at: datetime
    confirmed: bool
    confirmed_at: datetime | None
    # True until a lab staff member confirms it, and whenever the reference
    # range it was flagged against is itself unverified.
    unverified: bool
    is_synthetic: bool
    notice: str = NOTICE
