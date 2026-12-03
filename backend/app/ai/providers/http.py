"""Shared JSON-over-HTTPS helper for real providers.

Standard library only. Error messages carry the HTTP status or the error type,
never the request, the response body or the API key.
"""

import json
import os
import urllib.error
import urllib.request
from typing import Any

from app.ai.errors import AIConfigError, AIProviderError

# Socket timeout. The gateway also enforces AI_TIMEOUT_SECONDS on the whole call.
SOCKET_TIMEOUT_SECONDS = 30.0
MAX_RESPONSE_BYTES = 1_000_000


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would forward the API key to another address."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise AIConfigError(f"{name} is not set")
    return value


def post_json(url: str, headers: dict[str, str], payload: dict[str, Any]) -> Any:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "medical-super-app/0.1",
            **headers,
        },
        method="POST",
    )
    try:
        with _opener.open(request, timeout=SOCKET_TIMEOUT_SECONDS) as response:
            return json.loads(response.read(MAX_RESPONSE_BYTES))
    except urllib.error.HTTPError as error:
        raise AIProviderError(
            f"HTTP {error.code}", retryable=error.code == 429 or error.code >= 500
        ) from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        reason = getattr(error, "reason", error)
        raise AIProviderError(
            f"network error: {type(reason).__name__}", retryable=True
        ) from None
    except ValueError:
        raise AIProviderError("response is not valid JSON") from None
