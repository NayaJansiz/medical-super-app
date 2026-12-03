import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

NOTICE = (
    "Informational only, not medical advice. Data marked unverified has not been "
    "checked against a reliable source."
)
DOSE_HIDDEN = "Not shown: this drug's data is unverified."

SeverityName = Literal["none", "minor", "moderate", "severe"]
VerificationName = Literal["verified", "unverified"]


class DrugOut(BaseModel):
    id: uuid.UUID
    brand: str
    active_ingredient: str
    strength: str
    form: str
    manufacturer: str | None
    indications: str | None
    contraindications: str | None
    # Only filled when the drug's data is verified. Never from unverified data.
    dose_guidance: str | None
    dose_guidance_note: str | None
    source: str
    verification_status: VerificationName
    notice: str = NOTICE


class DrugSummary(BaseModel):
    id: uuid.UUID
    brand: str
    active_ingredient: str
    strength: str
    verification_status: VerificationName


class InteractionRequest(BaseModel):
    drug_ids: Annotated[list[uuid.UUID], Field(min_length=2, max_length=10)]

    @field_validator("drug_ids")
    @classmethod
    def _unique(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(set(value)) != len(value):
            raise ValueError("drug_ids must not contain duplicates")
        return value


class Finding(BaseModel):
    drug_a: DrugSummary
    drug_b: DrugSummary
    severity: SeverityName
    description: str
    source: str
    verification_status: VerificationName


class InteractionResult(BaseModel):
    drugs: list[DrugSummary]
    findings: list[Finding]
    overall_severity: SeverityName
    verification_status: VerificationName
    notice: str = NOTICE


class RowError(BaseModel):
    row: int
    message: str


class ImportResult(BaseModel):
    """On a dry run, created is how many rows would be created."""

    created: int
    skipped: int
    errors: list[RowError]
