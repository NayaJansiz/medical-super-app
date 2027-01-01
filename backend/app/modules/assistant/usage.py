"""Daily limits on questions that reach an AI model.

The free quota belongs to the whole app, so one person must not be able to use
it up. The counters are in the database because the free server restarts often.
"""

import os
import uuid
from datetime import date

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai import gateway
from app.ai.errors import AIConfigError, AILimitReachedError
from app.core.timeutil import utcnow
from app.modules.assistant.models import AssistantUsage

APP_SCOPE = "app"
# Free plans allow as little as 100 calls a day (Groq, checked 26 Dec 2026), and
# one question takes three: the emergency check, the search and the answer (four
# when the first answer is refused). Set the limits for the provider in use.
DEFAULT_APP_LIMIT = 40
DEFAULT_USER_LIMIT = 10


def _limit(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    if not raw.isdecimal():
        raise AIConfigError(f"{name} must be a whole number")
    return int(raw)


def _add_one(db: Session, day: date, scope: str, limit: int) -> bool:
    """Count one question, unless the limit is reached. Safe in parallel."""
    if limit < 1:
        return False
    row = (AssistantUsage.day == day, AssistantUsage.scope == scope)
    add = (
        update(AssistantUsage)
        .where(*row, AssistantUsage.questions < limit)
        .values(questions=AssistantUsage.questions + 1)
        .returning(AssistantUsage.questions)
        .execution_options(synchronize_session=False)
    )
    if db.execute(add).first() is not None:
        return True
    try:
        with db.begin_nested():
            db.add(AssistantUsage(day=day, scope=scope, questions=1))
        return True
    except IntegrityError:
        # The row exists: the limit is reached, or another request has just
        # made it. Asking again tells which.
        return db.execute(add).first() is not None


def count_question(db: Session, user_id: uuid.UUID) -> None:
    """Take one question from today's allowance, or raise AILimitReachedError.

    It commits, so that the shared row is not locked while the model thinks.
    """
    if not gateway.is_live():
        return
    day = utcnow().date()
    allowed = _add_one(
        db, day, str(user_id), _limit("AI_DAILY_LIMIT_PER_USER", DEFAULT_USER_LIMIT)
    ) and _add_one(db, day, APP_SCOPE, _limit("AI_DAILY_LIMIT", DEFAULT_APP_LIMIT))
    if not allowed:
        db.rollback()
        raise AILimitReachedError("daily limit")
    db.commit()
