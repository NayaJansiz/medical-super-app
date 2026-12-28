"""AI gateway: the only way feature code may call an AI model.

Configuration is read from environment variables at call time:
- AI_PROVIDER         "mock" (default) or "live"
- AI_KILL_SWITCH      "true"/"1"/"yes" blocks every call
- AI_TIMEOUT_SECONDS  time for the whole request, all attempts together
                      (default 20)
- the two providers of "live": see app/ai/providers/openai_compat.py

"live" asks the primary provider once, then the fallback once if one is set.
If neither answers in time the request fails: in development the mock answers
(AIResponse.provider says "mock"), but a hosted environment (staging,
production) never uses the mock and raises AIUnavailableError.

Message content is never logged.
"""

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError

from app.ai.breaker import CircuitBreaker
from app.ai.errors import (
    AIConfigError,
    AIDisabledError,
    AIGatewayError,
    AITimeoutError,
    AIUnavailableError,
    UnknownProviderError,
)
from app.ai.providers.base import Provider
from app.ai.providers.mock import MockProvider
from app.ai.providers.openai_compat import OpenAICompatProvider
from app.ai.schemas import AIRequest, AIResponse
from app.core.config import is_hosted

logger = logging.getLogger("app.ai.gateway")

DEFAULT_TIMEOUT_SECONDS = 20.0
# While a fallback is set, the primary leaves it at least this share of the time.
FALLBACK_SHARE = 0.4

MOCK = "mock"
LIVE = "live"
MODES = (LIVE, MOCK)
# In the order they are asked.
SLOTS = ("primary", "fallback")

_breakers = {slot: CircuitBreaker() for slot in SLOTS}


def reset_breakers() -> None:
    """For tests."""
    for slot in SLOTS:
        _breakers[slot] = CircuitBreaker()


def _kill_switch_on() -> bool:
    value = os.environ.get("AI_KILL_SWITCH", "false")
    return value.strip().lower() in {"true", "1", "yes"}


def timeout_seconds() -> float:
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


def _mode() -> str:
    mode = os.environ.get("AI_PROVIDER", "").strip().lower() or MOCK
    if mode not in MODES:
        raise UnknownProviderError(
            f"Unknown AI_PROVIDER {mode!r}. Known values: {', '.join(MODES)}"
        )
    return mode


def is_available() -> bool:
    """True when a question can get an answer: it says nothing about quotas."""
    if _kill_switch_on():
        return False
    if is_live():
        return bool(configured_slots())
    return not is_hosted()


def is_live() -> bool:
    """True when questions go to a real provider, which has a quota."""
    return _mode() == LIVE


def configured_slots() -> list[str]:
    """The live providers that have an address, in the order they are asked."""
    return [slot for slot in SLOTS if OpenAICompatProvider(slot).is_configured()]


def _call(provider: Provider, request: AIRequest, timeout: float) -> AIResponse:
    """One attempt against one provider, with a timeout."""
    name = provider.name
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
    return _call(MockProvider(), request, timeout)


def probe(slot: str, request: AIRequest) -> AIResponse:
    """Call one live provider once: no fallback (feasibility test)."""
    _check_kill_switch(request.task)
    return _call(OpenAICompatProvider(slot), request, timeout_seconds())


def _call_live(request: AIRequest, budget: float) -> AIResponse | None:
    """The first answer, or None when no provider gave one in time."""
    deadline = time.monotonic() + budget
    slots = [slot for slot in configured_slots() if _breakers[slot].allows()]
    for position, slot in enumerate(slots):
        # The switch may have been turned on while the first attempt ran.
        _check_kill_switch(request.task)
        timeout = deadline - time.monotonic()
        if position < len(slots) - 1:
            timeout -= budget * FALLBACK_SHARE
        if timeout <= 0:
            break
        try:
            response = _call(OpenAICompatProvider(slot), request, timeout)
        except Exception as error:  # any failure moves on to the next provider
            _breakers[slot].failed()
            detail = str(error) if isinstance(error, AIGatewayError) else ""
            logger.warning(
                "ai provider failed task=%s provider=%s error=%s %s",
                request.task,
                slot,
                type(error).__name__,
                detail,
            )
        else:
            _breakers[slot].succeeded()
            return response
    return None


def complete(request: AIRequest, timeout: float | None = None) -> AIResponse:
    """Route a request to the configured provider. See the module docstring.

    `timeout` is for a caller that shares one time budget between requests.
    """
    _check_kill_switch(request.task)
    if timeout is None:
        timeout = timeout_seconds()
    if timeout <= 0:
        raise AITimeoutError("no time left for this request")
    if is_live():
        response = _call_live(request, timeout)
        if response is not None:
            return response
        if not is_hosted():
            logger.warning("ai falling back to mock task=%s", request.task)
    return _call_mock(request, timeout)
