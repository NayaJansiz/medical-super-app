"""Circuit breaker: stop asking a provider that keeps failing.

Without it every question would first wait for the broken provider. Kept in
memory, per process: after a restart the first questions find out again.
"""

import threading
import time

FAILURES_TO_OPEN = 3
OPEN_SECONDS = 60.0


class CircuitBreaker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._failures = 0
        self._retry_at = 0.0

    def allows(self) -> bool:
        """After the pause one caller may try; the others keep skipping."""
        with self._lock:
            if self._failures < FAILURES_TO_OPEN:
                return True
            now = time.monotonic()
            if now < self._retry_at:
                return False
            self._retry_at = now + OPEN_SECONDS
            return True

    def succeeded(self) -> None:
        with self._lock:
            self._failures = 0

    def failed(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= FAILURES_TO_OPEN:
                self._retry_at = time.monotonic() + OPEN_SECONDS
