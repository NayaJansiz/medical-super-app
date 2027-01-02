"""POST /api/v1/assistant/chat: the safe health assistant.

Allowed: any logged-in user. The only record it can read is the patient's own,
and only after they turned that on (record.py). Each call writes one audit row (action
assistant.chat, outcome in `detail`). Neither the question nor the earlier
messages are stored. A patient can also ask for a step, such as saving a reading:
the reply only describes it (steps.py), and the patient's own tap carries it out.
A small per-user rate limit and two daily limits (usage.py) protect the model
budget. The emergency keywords run before the daily limits, never after them.
"""

import base64
import binascii
import time
import uuid
from collections import defaultdict, deque
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.ai import doctor_page, gateway, lab_photo
from app.ai.assistant import Citation, answer
from app.ai.conversation import Turn
from app.ai.errors import AIGatewayError, AILimitReachedError
from app.core.errors import AppError
from app.modules.assistant import record, steps
from app.modules.assistant.usage import count_question
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentUser, DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role

router = APIRouter(prefix="/api/v1")

PatientOnly = Annotated[User, Depends(require_roles(Role.PATIENT))]

RATE_LIMIT_CALLS = 20
RATE_LIMIT_WINDOW_SECONDS = 60.0
MAX_PHOTO_BYTES = 1_500_000

Question = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]

_recent_calls: dict[uuid.UUID, deque[float]] = defaultdict(deque)


def reset_rate_limits() -> None:
    """For tests."""
    _recent_calls.clear()


def _check_rate_limit(user_id: uuid.UUID) -> None:
    now = time.monotonic()
    calls = _recent_calls[user_id]
    while calls and now - calls[0] > RATE_LIMIT_WINDOW_SECONDS:
        calls.popleft()
    if len(calls) >= RATE_LIMIT_CALLS:
        raise AppError(429, "RATE_LIMITED", "Too many questions. Please wait a minute.")
    calls.append(now)


@contextmanager
def _ai_errors() -> Iterator[None]:
    """For what is not a chat reply, and so has no fixed text of its own."""
    try:
        yield
    except AILimitReachedError:
        raise AppError(429, "DAILY_LIMIT", "No more questions today.") from None
    except AIGatewayError:
        raise AppError(
            503, "ASSISTANT_UNAVAILABLE", "The assistant is not available."
        ) from None


class EarlierTurn(BaseModel):
    question: Annotated[str, StringConstraints(max_length=1000)]
    answer: Annotated[str, StringConstraints(max_length=8000)]


def _turns(history: list[EarlierTurn]) -> tuple[Turn, ...]:
    return tuple(Turn(question=t.question, answer=t.answer) for t in history)


class ChatRequest(BaseModel):
    question: Question
    # Kept by the browser, oldest first. It is used for this reply and not stored.
    history: list[EarlierTurn] = Field(default=[], max_length=20)


class ChatResponse(BaseModel):
    outcome: str
    text: str
    language: str
    citations: list[Citation]
    unverified: bool
    emergency_categories: list[str]
    # The patient's own record went to the model with this question.
    used_record: bool
    # A step for the person to confirm. Nothing has been saved or booked.
    action: steps.Action | None


class DoctorPageRequest(BaseModel):
    history: list[EarlierTurn] = Field(min_length=1, max_length=20)
    language: Literal["ar", "en"]


class LabPhoto(BaseModel):
    """A JPEG in base64. The browser makes it small and removes its metadata."""

    image: str = Field(min_length=1, max_length=MAX_PHOTO_BYTES * 4 // 3 + 4)

    @field_validator("image")
    @classmethod
    def _check_jpeg(cls, value: str) -> str:
        try:
            start = base64.b64decode(value, validate=True)[:3]
        except (binascii.Error, ValueError):
            raise ValueError("image must be base64") from None
        if start != b"\xff\xd8\xff":
            raise ValueError("image must be a JPEG")
        return value


class RecordAccess(BaseModel):
    allowed: bool


class AssistantStatus(BaseModel):
    available: bool


@router.get("/assistant/status", response_model=AssistantStatus)
def status(user: CurrentUser) -> AssistantStatus:
    """Allowed: any logged-in role. Home links to the assistant when it is on."""
    try:
        available = gateway.is_available()
    except AIGatewayError:
        available = False
    return AssistantStatus(available=available)


@router.get("/assistant/record-access", response_model=RecordAccess)
def record_access(patient: PatientOnly, db: DbSession) -> RecordAccess:
    """Allowed: patient. Whether the assistant may use my record."""
    return RecordAccess(allowed=record.is_allowed(db, patient.id))


@router.put("/assistant/record-access", response_model=RecordAccess)
def set_record_access(
    payload: RecordAccess, patient: PatientOnly, db: DbSession
) -> RecordAccess:
    """Allowed: patient. Works from the next question on."""
    record.set_allowed(db, patient, payload.allowed)
    return payload


@router.post("/assistant/lab-photo", response_model=lab_photo.LabReport)
def read_lab_photo(
    payload: LabPhoto, patient: PatientOnly, db: DbSession
) -> lab_photo.LabReport:
    """Allowed: patient. A draft of the results on the photo, to compare with the
    paper. Neither the photo nor the results are stored."""
    _check_rate_limit(patient.id)
    user_id = patient.id
    with _ai_errors():
        count_question(db, user_id)
        report = lab_photo.read(payload.image)
    audit.log(
        db,
        actor_id=user_id,
        action="assistant.lab_photo",
        resource_type="assistant",
        detail=f"rows:{len(report.results)}",
    )
    db.commit()
    return report


@router.post("/assistant/doctor-page", response_model=doctor_page.DoctorPage)
def write_doctor_page(
    payload: DoctorPageRequest, patient: PatientOnly, db: DbSession
) -> doctor_page.DoctorPage:
    """Allowed: patient. Notes from this conversation to take to a doctor. The
    browser adds the record. Nothing is stored."""
    _check_rate_limit(patient.id)
    user_id, name = patient.id, patient.full_name
    with _ai_errors():
        count_question(db, user_id)
        page = doctor_page.write(_turns(payload.history), payload.language, (name,))
    audit.log(
        db,
        actor_id=user_id,
        action="assistant.doctor_page",
        resource_type="assistant",
    )
    db.commit()
    return page


@router.post("/assistant/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, user: CurrentUser, db: DbSession) -> ChatResponse:
    """Allowed: any logged-in role. See the module docstring."""
    _check_rate_limit(user.id)
    # Read now: counting commits, and that would load the user again.
    user_id = user.id
    is_patient = user.role == Role.PATIENT.value
    result = answer(
        payload.question,
        before_model_call=lambda: count_question(db, user_id),
        names=(user.full_name,),
        read_record=(lambda: record.read(db, user_id)) if is_patient else None,
        can_act=is_patient,
        history=_turns(payload.history),
    )
    result, action = steps.prepare(db, result, payload.question)
    detail: str = result.outcome
    if action is not None:
        detail += f":{action.type}"
    if result.emergency_categories:
        detail += ":" + ",".join(result.emergency_categories)
    audit.log(
        db,
        actor_id=user_id,
        action="assistant.chat",
        resource_type="assistant",
        detail=detail,
    )
    db.commit()
    return ChatResponse(
        outcome=result.outcome,
        text=result.text,
        language=result.language,
        citations=result.citations,
        unverified=result.unverified,
        emergency_categories=result.emergency_categories,
        used_record=result.used_record,
        action=action,
    )
