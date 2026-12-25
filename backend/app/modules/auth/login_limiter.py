"""Login rate limiting: slows password guessing.

Failures are counted per (client address, email), per client address and per
email, in memory, over a sliding window. Too many failures give 429
RATE_LIMITED until the window passes. A success clears the (address, email)
counter only. The per-email limit does not trust the address, which a caller
may be able to forge behind a proxy. It is set higher than the pair limit, so
locking a real user out takes a deliberate attack and ends with the window.
Limit: one server only, because the state is in memory (E2 moves it to the
database).
"""

import time
from collections import defaultdict, deque

from app.core.errors import AppError

MAX_FAILURES_PER_PAIR = 5
MAX_FAILURES_PER_ADDRESS = 30
MAX_FAILURES_PER_EMAIL = 20
WINDOW_SECONDS = 15 * 60.0
_MAX_TRACKED_KEYS = 5000

_by_pair: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_by_address: dict[str, deque[float]] = defaultdict(deque)
_by_email: dict[str, deque[float]] = defaultdict(deque)


def reset() -> None:
    """For tests."""
    _by_pair.clear()
    _by_address.clear()
    _by_email.clear()


def _prune(events: deque[float], now: float) -> None:
    while events and now - events[0] > WINDOW_SECONDS:
        events.popleft()


def _sweep_table[K](table: dict[K, deque[float]], now: float) -> None:
    if len(table) <= _MAX_TRACKED_KEYS:
        return
    for key in list(table):
        _prune(table[key], now)
        if not table[key]:
            del table[key]


def _sweep(now: float) -> None:
    _sweep_table(_by_pair, now)
    _sweep_table(_by_address, now)
    _sweep_table(_by_email, now)


def _key(address: str, email: str) -> tuple[str, str]:
    return address, email.strip().lower()


def check(address: str, email: str) -> None:
    """Raise 429 if this address or this address+email has failed too often."""
    now = time.monotonic()
    pair = _by_pair[_key(address, email)]
    overall = _by_address[address]
    account = _by_email[_key(address, email)[1]]
    _prune(pair, now)
    _prune(overall, now)
    _prune(account, now)
    if (
        len(pair) >= MAX_FAILURES_PER_PAIR
        or len(overall) >= MAX_FAILURES_PER_ADDRESS
        or len(account) >= MAX_FAILURES_PER_EMAIL
    ):
        raise AppError(
            429,
            "RATE_LIMITED",
            "Too many failed sign-in attempts. Please wait a few minutes.",
        )


def record_failure(address: str, email: str) -> None:
    now = time.monotonic()
    _sweep(now)
    _by_pair[_key(address, email)].append(now)
    _by_address[address].append(now)
    _by_email[_key(address, email)[1]].append(now)


def record_success(address: str, email: str) -> None:
    _by_pair.pop(_key(address, email), None)
