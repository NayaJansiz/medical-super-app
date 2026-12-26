"""Settings read from environment variables at call time."""

import os
from datetime import timedelta

SESSION_COOKIE_NAME = "session"
DEFAULT_SESSION_DAYS = 7


def session_ttl() -> timedelta:
    raw = os.getenv("SESSION_TTL_DAYS", str(DEFAULT_SESSION_DAYS))
    try:
        days = int(raw)
    except ValueError:
        days = DEFAULT_SESSION_DAYS
    return timedelta(days=days if days > 0 else DEFAULT_SESSION_DAYS)


def cookie_secure() -> bool:
    """Cookies are Secure everywhere except local development."""
    return os.getenv("APP_ENV", "development").strip().lower() != "development"


HOSTED_ENVS = ("staging", "production")


def is_hosted() -> bool:
    """True where real people can reach the app."""
    return os.getenv("APP_ENV", "").strip().lower() in HOSTED_ENVS


def running_commit() -> str | None:
    """The commit this server was built from. Render sets it; None elsewhere."""
    return os.getenv("RENDER_GIT_COMMIT", "").strip() or None


REGISTRATION_MODES = ("open", "invite", "closed")
MIN_INVITE_CODE_LENGTH = 12


def registration_invite_code() -> str:
    return os.getenv("REGISTRATION_INVITE_CODE", "").strip()


def registration_mode() -> str:
    """Who may create an account: "open", "invite" or "closed".

    Unset means invite when hosted and open elsewhere. An unknown value, or
    invite without a long enough code, means closed: the safe failure.
    """
    default = "invite" if is_hosted() else "open"
    mode = os.getenv("REGISTRATION_MODE", "").strip().lower() or default
    if mode not in REGISTRATION_MODES:
        return "closed"
    if mode == "invite" and len(registration_invite_code()) < MIN_INVITE_CODE_LENGTH:
        return "closed"
    return mode


DEFAULT_JITSI_BASE_URL = "https://meet.jit.si"


def jitsi_base_url() -> str:
    """Base address for video rooms. Rooms get an unguessable random name."""
    raw = os.getenv("JITSI_BASE_URL", "").strip().rstrip("/")
    return raw or DEFAULT_JITSI_BASE_URL
