"""Who may create an account, and how often one address may try.

Until Gate G3 the live database holds synthetic people only, so every account
created on a hosted site is stored with is_synthetic = true, also while
registration is "open". Gate G3 has to change this on purpose.
"""

import secrets
import time
from collections import deque

from app.core.config import (
    is_hosted,
    registration_invite_code,
    registration_mode,
)
from app.core.errors import AppError
from app.modules.auth.roles import Role

MAX_ATTEMPTS_PER_ADDRESS = 10
WINDOW_SECONDS = 60 * 60.0
_MAX_TRACKED_KEYS = 5000

_attempts: dict[str, deque[float]] = {}


def reset() -> None:
    """For tests."""
    _attempts.clear()


def _prune(events: deque[float], now: float) -> None:
    while events and now - events[0] > WINDOW_SECONDS:
        events.popleft()


def check_rate(address: str) -> None:
    """Count this attempt; raise 429 after too many from one address."""
    now = time.monotonic()
    if len(_attempts) > _MAX_TRACKED_KEYS:
        for key in list(_attempts):
            _prune(_attempts[key], now)
            if not _attempts[key]:
                del _attempts[key]
    events = _attempts.setdefault(address, deque())
    _prune(events, now)
    if len(events) >= MAX_ATTEMPTS_PER_ADDRESS:
        raise AppError(
            429, "RATE_LIMITED", "Too many sign-up attempts. Please try again later."
        )
    events.append(now)


def check_allowed(invite_code: str | None) -> bool:
    """Raise 403 if not allowed. Returns is_synthetic for the new account."""
    mode = registration_mode()
    if mode == "open":
        return is_hosted()
    if mode == "closed":
        raise AppError(403, "REGISTRATION_CLOSED", "Registration is closed.")
    given = (invite_code or "").strip().encode()
    if not secrets.compare_digest(given, registration_invite_code().encode()):
        raise AppError(403, "INVITE_REQUIRED", "A valid invite code is needed.")
    return True


def check_role(role: str, *, is_synthetic: bool) -> None:
    """Anyone may try the demo as a doctor; nobody becomes a real doctor this way.

    Hosted accounts are all synthetic today, so this only starts to refuse when
    Gate G3 allows real accounts.
    """
    if role == Role.DOCTOR.value and is_hosted() and not is_synthetic:
        raise AppError(
            403, "ROLE_NOT_ALLOWED", "Doctor accounts are created by an admin."
        )
