"""POST /api/v1/assistant/chat: the safe health assistant.

Allowed: any logged-in user. The assistant never reads patient records, so it
needs no consent check. Each call writes one audit row (action
assistant.chat, outcome in `detail`). Neither the question nor the earlier
messages are stored.
A small per-user rate limit and two daily limits (usage.py) protect the model
budget. The emergency keywords run before the daily limits, never after them.
"""

import time
import uuid
from collections import defaultdict, deque
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.ai import gateway
from app.ai.assistant import Citation, answer
from app.ai.conversation import Turn
from app.ai.errors import AIGatewayError
from app.core.errors import AppError
from app.modules.assistant.usage import count_question
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentUser, DbSession

router = APIRouter(prefix="/api/v1")

RATE_LIMIT_CALLS = 20
RATE_LIMIT_WINDOW_SECONDS = 60.0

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


class EarlierTurn(BaseModel):
    question: Annotated[str, StringConstraints(max_length=1000)]
    answer: Annotated[str, StringConstraints(max_length=8000)]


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


@router.post("/assistant/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, user: CurrentUser, db: DbSession) -> ChatResponse:
    """Allowed: any logged-in role. See the module docstring."""
    _check_rate_limit(user.id)
    # Read now: counting commits, and that would load the user again.
    user_id = user.id
    result = answer(
        payload.question,
        before_model_call=lambda: count_question(db, user_id),
        names=(user.full_name,),
        history=tuple(
            Turn(question=turn.question, answer=turn.answer) for turn in payload.history
        ),
    )
    detail: str = result.outcome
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
    )
