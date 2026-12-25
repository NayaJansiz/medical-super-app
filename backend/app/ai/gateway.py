"""AI gateway: the only way feature code may call an AI model.

Configuration is read from environment variables at call time:
- AI_PROVIDER         "mock" (default), "gemini" or "groq"
- AI_KILL_SWITCH      "true"/"1"/"yes" blocks every call
- AI_TIMEOUT_SECONDS  timeout per attempt in seconds (default 10)

A real provider is retried once after a temporary failure (timeout, network,
HTTP 429 or 5xx). If it still fails, or its key is missing, the mock answers
and AIResponse.provider says "mock". Hosted environments (staging, production)
never use the mock: they raise AIUnavailableError instead.

Message content is never logged.
"""

import logging
import os
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError

from app.ai.errors import (
    AIConfigError,
    AIDisabledError,
    AIGatewayError,
    AIProviderError,
    AITimeoutError,
    AIUnavailableError,
    UnknownProviderError,
)
from app.ai.providers.base import Provider
from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.groq import GroqProvider
from app.ai.providers.mock import MockProvider
from app.ai.schemas import AIRequest, AIResponse
from app.core.config import is_hosted

logger = logging.getLogger("app.ai.gateway")

DEFAULT_PROVIDER = "mock"
DEFAULT_TIMEOUT_SECONDS = 10.0

# Provider registry: name -> factory.
PROVIDERS: dict[str, Callable[[], Provider]] = {
    "mock": MockProvider,
    "gemini": GeminiProvider,
    "groq": GroqProvider,
}
# Providers that use the network. Only these are retried and fall back to mock.
REMOTE_PROVIDERS = frozenset({"gemini", "groq"})


def _kill_switch_on() -> bool:
    value = os.environ.get("AI_KILL_SWITCH", "false")
    return value.strip().lower() in {"true", "1", "yes"}


def _timeout_seconds() -> float:
    raw = os.environ.get("AI_TIMEOUT_SECONDS")
    if raw is None or raw.strip() == "":
        return DEFAULT_TIMEOUT_SECONDS
    try:
        value = float(raw)
    except ValueError:
        raise AIConfigError(
            f"AI_TIMEOUT_SECONDS must be a number, got {raw!r}"
        ) from None
    if value <= 0:
        raise AIConfigError("AI_TIMEOUT_SECONDS must be greater than 0")
    return value


def _get_provider_name() -> str:
    name = os.environ.get("AI_PROVIDER", DEFAULT_PROVIDER).strip().lower()
    return name or DEFAULT_PROVIDER


def _build_provider(name: str) -> Provider:
    factory = PROVIDERS.get(name)
    if factory is None:
        known = ", ".join(sorted(PROVIDERS))
        raise UnknownProviderError(
            f"Unknown AI provider {name!r}. Known providers: {known}"
        )
    return factory()


def _call(name: str, request: AIRequest, timeout: float) -> AIResponse:
    """One attempt against one provider, with a timeout."""
    provider = _build_provider(name)
    start = time.monotonic()
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(provider.complete, request)
    try:
        response = future.result(timeout=timeout)
    except FutureTimeoutError:
        latency_ms = int((time.monotonic() - start) * 1000)
        logger.error(
            "ai call timed out task=%s provider=%s latency_ms=%d",
            request.task,
            name,
            latency_ms,
        )
        raise AITimeoutError(
            f"Provider {name!r} did not answer within {timeout} seconds"
        ) from None
    finally:
        # Do not wait for a stuck provider thread.
        executor.shutdown(wait=False, cancel_futures=True)

    latency_ms = int((time.monotonic() - start) * 1000)
    logger.info(
        "ai call ok task=%s provider=%s latency_ms=%d",
        request.task,
        name,
        latency_ms,
    )
    return response


def _check_kill_switch(task: str) -> None:
    if _kill_switch_on():
        logger.warning("ai call blocked by kill switch task=%s", task)
        raise AIDisabledError("AI is disabled (AI_KILL_SWITCH is on)")


def _call_mock(request: AIRequest, timeout: float) -> AIResponse:
    if is_hosted():
        logger.error("ai unavailable task=%s: no mock when hosted", request.task)
        raise AIUnavailableError("No AI provider is available")
    return _call(DEFAULT_PROVIDER, request, timeout)


def probe(name: str, request: AIRequest) -> AIResponse:
    """Call one named provider once: no retry, no fallback (feasibility test)."""
    _check_kill_switch(request.task)
    return _call(name, request, _timeout_seconds())


def complete(request: AIRequest) -> AIResponse:
    """Route a request to the configured provider. See the module docstring."""
    _check_kill_switch(request.task)
    name = _get_provider_name()
    timeout = _timeout_seconds()
    if name == DEFAULT_PROVIDER:
        return _call_mock(request, timeout)
    if name not in REMOTE_PROVIDERS:
        return _call(name, request, timeout)

    for attempt in (1, 2):
        try:
            return _call(name, request, timeout)
        except Exception as error:  # any provider failure ends in the fallback
            retryable = isinstance(error, AITimeoutError) or (
                isinstance(error, AIProviderError) and error.retryable
            )
            detail = str(error) if isinstance(error, AIGatewayError) else ""
            logger.warning(
                "ai provider failed task=%s provider=%s attempt=%d error=%s %s",
                request.task,
                name,
                attempt,
                type(error).__name__,
                detail,
            )
            if not retryable:
                break
        # The switch may have been turned on while the first attempt ran.
        _check_kill_switch(request.task)

    if not is_hosted():
        logger.warning("ai falling back to mock task=%s", request.task)
    return _call_mock(request, timeout)
