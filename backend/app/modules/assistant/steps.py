"""Turns a step that the assistant prepared into what the screen shows.

Nothing is written here. The person's tap calls the same API as the app's own
pages, with the same checks and the same audit entries.
"""

import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.ai import actions
from app.ai.assistant import AssistantAnswer, ask_numbers
from app.ai.text import has_arabic, normalize
from app.core.timeutil import utcnow
from app.modules.care import service as care
from app.modules.care.schemas import DoctorListItem
from app.modules.readings.models import Kind
from app.modules.readings.schemas import ReadingCreate

VISITS_SHOWN = 3

NO_VISITS = {
    "en": "I found no free time for this. You can look through all the doctors.",
    "ar": "لم أجد وقتًا متاحًا لهذا الطلب. يمكنك تصفح كل الأطباء.",
}

# Words in a name or a specialty that say nothing about which doctor it is.
_COMMON = {
    "doctor",
    "specialist",
    "medicine",
    "surgery",
    "surgeon",
    "test",
    "demo",
    "دكتور",
    "دكتوره",
    "طبيب",
    "طبيبه",
    "اخصايي",
    "امراض",
    "جراحه",
    "طب",
}


class SaveReading(BaseModel):
    type: Literal["save_reading"] = "save_reading"
    kind: Kind
    value: float
    diastolic: float | None


class FreeVisit(BaseModel):
    slot_id: uuid.UUID
    starts_at: datetime
    doctor_name: str | None
    specialty: str


class BookVisit(BaseModel):
    type: Literal["book_visit"] = "book_visit"
    # The soonest first. Empty when no doctor fits or none has a free time.
    visits: list[FreeVisit]


class OpenPage(BaseModel):
    type: Literal["open_page"] = "open_page"
    page: actions.Page


Action = Annotated[SaveReading | BookVisit | OpenPage, Field(discriminator="type")]


def _words(text: str) -> set[str]:
    return set(normalize(text).split()) - _COMMON


def _stems(text: str) -> set[str]:
    """The start of each word, so "cardiology" meets "cardiologist"."""
    words = (re.sub(r"^ال", "", word) for word in _words(text))
    return {word[: 3 if has_arabic(word) else 5] for word in words if len(word) > 2}


def _fitting(
    doctors: list[DoctorListItem], specialties: tuple[str, ...], question: str
) -> list[DoctorListItem]:
    """The doctors named in the question, or those with the wanted specialty."""
    said = _words(question)
    named = [
        doctor
        for doctor in doctors
        if {word for word in _words(doctor.full_name or "") if len(word) > 2} & said
    ]
    if named or not specialties:
        return named or doctors
    stems = _stems(" ".join(specialties))
    return [doctor for doctor in doctors if _stems(doctor.specialty) & stems]


def _find_visits(
    db: Session, specialties: tuple[str, ...], question: str
) -> list[FreeVisit]:
    doctors = {
        doctor.id: doctor
        for doctor in _fitting(care.list_doctors(db), specialties, question)
    }
    return [
        FreeVisit(
            slot_id=slot.id,
            starts_at=slot.starts_at,
            doctor_name=doctors[slot.doctor_id].full_name,
            specialty=doctors[slot.doctor_id].specialty,
        )
        for slot in care.next_open_slots(db, list(doctors), VISITS_SHOWN)
    ]


def _reading(wanted: actions.SaveReading) -> SaveReading | None:
    """None when the app would refuse the numbers."""
    value, *lower = wanted.numbers
    try:
        reading = ReadingCreate(
            kind=Kind(wanted.kind),
            value=value,
            diastolic=lower[0] if lower else None,
            measured_at=utcnow(),
        )
    except ValidationError:
        return None
    return SaveReading(
        kind=reading.kind, value=reading.value, diastolic=reading.diastolic
    )


def prepare(
    db: Session, result: AssistantAnswer, question: str
) -> tuple[AssistantAnswer, Action | None]:
    """The step to show, and the reply that fits it."""
    wanted = result.wanted
    if wanted is None:
        return result, None
    if isinstance(wanted, actions.OpenPage):
        return result, OpenPage(page=wanted.page)
    if isinstance(wanted, actions.SaveReading):
        reading = _reading(wanted)
        return (result, reading) if reading else (ask_numbers(result.language), None)
    visits = _find_visits(db, wanted.specialties, question)
    if not visits:
        result = result.model_copy(update={"text": NO_VISITS[result.language]})
    return result, BookVisit(visits=visits)
