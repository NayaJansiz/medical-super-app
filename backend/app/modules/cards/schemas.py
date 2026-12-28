import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints


class CardShareCreate(BaseModel):
    # An hour, a day or a week.
    hours: Literal[1, 24, 168] = 24


class CardShareOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    expires_at: datetime


class NewCardShareOut(CardShareOut):
    """The only answer that ever holds the code."""

    token: str


class CardOpen(BaseModel):
    token: Annotated[str, StringConstraints(min_length=1, max_length=100)]


class CardVisit(BaseModel):
    starts_at: datetime
    doctor_name: str | None
    specialty: str


class SharedCardOut(BaseModel):
    """What a stranger with a code sees: the card, and no ids or contacts."""

    full_name: str | None
    allergies: str | None
    medical_history: str | None
    medication_history: str | None
    surgeries: str | None
    updated_at: datetime
    visits: list[CardVisit]
    expires_at: datetime
