"""Startup checks. Run before the server starts:  python -m app.core.startup

The server must refuse to boot with a missing or unsafe setting, because a
quiet default in production (an unset APP_ENV turns off Secure cookies and
HSTS) is worse than a loud failure. Values are never printed, only names.
"""

import os
import sys
from collections.abc import Mapping

from app.core.config import REGISTRATION_MODES

ALLOWED_ENVS = ("development", "test", "staging", "production")


def startup_problems(env: Mapping[str, str] | None = None) -> list[str]:
    """Return a list of problems. An empty list means the settings are safe."""
    values = os.environ if env is None else env
    problems: list[str] = []

    app_env = values.get("APP_ENV", "").strip().lower()
    if not app_env:
        problems.append("APP_ENV is not set (use development, staging or production)")
    elif app_env not in ALLOWED_ENVS:
        problems.append(
            f"APP_ENV has an unknown value (allowed: {', '.join(ALLOWED_ENVS)})"
        )

    if not values.get("DATABASE_URL", "").strip():
        problems.append("DATABASE_URL is not set")

    mode = values.get("REGISTRATION_MODE", "").strip().lower()
    if mode and mode not in REGISTRATION_MODES:
        problems.append(
            "REGISTRATION_MODE has an unknown value "
            f"(allowed: {', '.join(REGISTRATION_MODES)})"
        )

    return problems


def main() -> int:
    problems = startup_problems()
    if not problems:
        return 0
    print("Refusing to start:", file=sys.stderr)
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
