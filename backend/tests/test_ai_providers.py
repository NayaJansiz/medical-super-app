"""Real providers, tested without any network access."""

import io
import json
import logging
import time
import urllib.error
from typing import Any

import pytest

from app.ai import gateway
from app.ai.assistant import answer
from app.ai.errors import AIDisabledError, AIProviderError, AIUnavailableError
from app.ai.providers import http
from app.ai.retrieval import Reference
from app.ai.schemas import AIRequest, AIResponse, Message

KEY = "test-key-not-real-123"
SECRET_TEXT = "question-text-98765"
BODIES: dict[str, Any] = {
    "gemini": {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "thinking", "thought": True},
                        {"text": "Hello [1]."},
                    ]
                }
            }
        ]
    },
    "groq": {"choices": [{"message": {"content": "Hello [1]."}}]},
}


class FakeOpener:
    """Stands in for urllib: plays `outcomes` in order, records requests."""

    def __init__(self, *outcomes: Any) -> None:
        self.outcomes = list(outcomes)
        self.requests: list[Any] = []

    def open(self, request: Any, timeout: float) -> io.BytesIO:
        self.requests.append(request)
        outcome = self.outcomes[min(len(self.requests), len(self.outcomes)) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        raw = outcome if isinstance(outcome, bytes) else json.dumps(outcome).encode()
        return io.BytesIO(raw)


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://x", code, "error", None, None)  # type: ignore[arg-type]


def make_request() -> AIRequest:
    return AIRequest(
        task="chat",
        messages=[
            Message(role="system", content="rules"),
            Message(role="user", content=SECRET_TEXT),
        ],
    )


def use(
    monkeypatch: pytest.MonkeyPatch, name: str, *outcomes: Any, key: bool = True
) -> FakeOpener:
    opener = FakeOpener(*outcomes)
    monkeypatch.setattr(http, "_opener", opener)
    monkeypatch.setenv("AI_PROVIDER", name)
    if key:
        monkeypatch.setenv(f"{name.upper()}_API_KEY", KEY)
    return opener


@pytest.mark.parametrize("name", ["gemini", "groq"])
def test_success_sends_key_in_header_only(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    opener = use(monkeypatch, name, BODIES[name])
    response = gateway.complete(make_request())
    assert (response.provider, response.text) == (name, "Hello [1].")
    sent = opener.requests[0]
    assert sent.full_url.startswith("https://")
    assert KEY not in sent.full_url
    assert KEY.encode() not in sent.data
    assert any(KEY in value for value in sent.headers.values())
    assert SECRET_TEXT.encode() in sent.data


@pytest.mark.parametrize("name", ["gemini", "groq"])
@pytest.mark.parametrize(
    ("failure", "attempts"),
    [
        (http_error(429), 2),
        (http_error(503), 2),
        (urllib.error.URLError(OSError("down")), 2),
        (TimeoutError(), 2),
        (http_error(302), 1),
        (http_error(400), 1),
        (http_error(403), 1),
        (b"not json", 1),
        ({"unexpected": True}, 1),
        (RuntimeError("boom"), 1),
    ],
)
def test_failures_retry_then_fall_back_to_mock(
    monkeypatch: pytest.MonkeyPatch, name: str, failure: Any, attempts: int
) -> None:
    opener = use(monkeypatch, name, failure)
    response = gateway.complete(make_request())
    assert response.provider == "mock"
    assert len(opener.requests) == attempts


@pytest.mark.parametrize("name", ["mock", "groq"])
@pytest.mark.parametrize("env", ["production", "staging"])
def test_hosted_never_answers_from_the_mock(
    monkeypatch: pytest.MonkeyPatch, env: str, name: str
) -> None:
    use(monkeypatch, "groq", http_error(400))
    monkeypatch.setenv("AI_PROVIDER", name)
    monkeypatch.setenv("APP_ENV", env)
    with pytest.raises(AIUnavailableError):
        gateway.complete(make_request())
    assert answer("I have a mild headache").outcome == "unavailable"


def test_retry_can_succeed(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = use(monkeypatch, "groq", http_error(500), BODIES["groq"])
    assert gateway.complete(make_request()).provider == "groq"
    assert len(opener.requests) == 2


@pytest.mark.parametrize("name", ["gemini", "groq"])
def test_missing_key_falls_back_without_a_call(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    opener = use(monkeypatch, name, BODIES[name], key=False)
    assert gateway.complete(make_request()).provider == "mock"
    assert opener.requests == []


def test_slow_provider_is_retried_then_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[int] = []

    class Slow:
        def complete(self, request: AIRequest) -> AIResponse:
            calls.append(1)
            time.sleep(0.5)
            return AIResponse(text="late", provider="groq")

    monkeypatch.setitem(gateway.PROVIDERS, "groq", Slow)
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("AI_TIMEOUT_SECONDS", "0.05")
    assert gateway.complete(make_request()).provider == "mock"
    assert len(calls) == 2


def test_kill_switch_blocks_real_provider_and_probe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = use(monkeypatch, "groq", BODIES["groq"])
    monkeypatch.setenv("AI_KILL_SWITCH", "true")
    with pytest.raises(AIDisabledError):
        gateway.complete(make_request())
    with pytest.raises(AIDisabledError):
        gateway.probe("groq", make_request())
    assert opener.requests == []


def test_probe_never_retries_or_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = use(monkeypatch, "groq", http_error(500))
    with pytest.raises(AIProviderError, match="HTTP 500"):
        gateway.probe("groq", make_request())
    assert len(opener.requests) == 1


def test_logs_hold_no_key_or_question(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    use(monkeypatch, "gemini", http_error(500))
    with caplog.at_level(logging.DEBUG):
        gateway.complete(make_request())
    assert "falling back to mock" in caplog.text
    assert KEY not in caplog.text
    assert SECRET_TEXT not in caplog.text


@pytest.mark.parametrize(
    ("reply", "verified", "unverified"),
    [
        ("Rest helps [1]. Fluids help [1].", True, False),
        ("Rest helps [1]. Fluids help.", True, True),
        ("Rest helps\nFluids help [1].", True, True),
        ("Rest helps [1].", False, True),
    ],
)
def test_real_model_answer_unverified_unless_every_claim_cited(
    monkeypatch: pytest.MonkeyPatch, reply: str, verified: bool, unverified: bool
) -> None:
    reference = Reference(
        id="r",
        keywords=(),
        title_en="T",
        title_ar="T",
        text_en="x",
        text_ar="x",
        source="s",
        verified=verified,
        is_synthetic=True,
    )
    monkeypatch.setattr("app.ai.assistant.retrieve", lambda _: [reference])
    use(monkeypatch, "groq", {"choices": [{"message": {"content": reply}}]})
    result = answer("I have a fever")
    assert result.outcome == "answered"
    assert result.unverified is unverified


def test_unsafe_real_model_output_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    body = {"choices": [{"message": {"content": "Take 500 mg [1]."}}]}
    use(monkeypatch, "groq", body)
    assert answer("I have a fever").outcome == "blocked"


def test_emergency_never_reaches_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = use(monkeypatch, "groq", BODIES["groq"])
    assert answer("I have chest pain").outcome == "escalated"
    assert opener.requests == []
