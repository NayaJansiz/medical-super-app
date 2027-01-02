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
from app.ai.breaker import FAILURES_TO_OPEN
from app.ai.errors import (
    AIConfigError,
    AIDisabledError,
    AIProviderError,
    AIUnavailableError,
)
from app.ai.providers import http
from app.ai.retrieval import Reference
from app.ai.schemas import AIRequest, AIResponse, Message

KEY = "test-key-not-real-123"
SECRET_TEXT = "question-text-98765"
PRIMARY_URL = "https://primary.example/v1"
FALLBACK_URL = "https://fallback.example/openai/v1/"
# The shape of the public OpenAI-style API, not a recording: no provider has
# been chosen yet (DEC2). Replace it with a scrubbed recording once one is.
GOOD: dict[str, Any] = {
    "id": "chatcmpl-1",
    "object": "chat.completion",
    "model": "example-model",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "Hello [1].",
                "reasoning": "private thoughts",
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
}


def reply(text: Any, finish: str | None = "stop") -> dict[str, Any]:
    return {"choices": [{"message": {"content": text}, "finish_reason": finish}]}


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
    monkeypatch: pytest.MonkeyPatch, *outcomes: Any, fallback: bool = True
) -> FakeOpener:
    opener = FakeOpener(*outcomes)
    monkeypatch.setattr(http, "_opener", opener)
    monkeypatch.setenv("AI_PROVIDER", "live")
    monkeypatch.setenv("AI_BASE_URL", PRIMARY_URL)
    monkeypatch.setenv("AI_MODEL", "big-model")
    monkeypatch.setenv("AI_API_KEY", KEY)
    if fallback:
        monkeypatch.setenv("AI_FALLBACK_BASE_URL", FALLBACK_URL)
        monkeypatch.setenv("AI_FALLBACK_MODEL", "small-model")
        monkeypatch.setenv("AI_FALLBACK_API_KEY", KEY)
    return opener


def hosts(opener: FakeOpener) -> list[str]:
    return [request.host.split(".")[0] for request in opener.requests]


def test_the_request_has_the_agreed_shape_and_hides_the_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = use(monkeypatch, GOOD)
    response = gateway.complete(make_request())
    assert (response.provider, response.text) == ("primary", "Hello [1].")
    sent = opener.requests[0]
    assert sent.full_url == "https://primary.example/v1/chat/completions"
    assert sent.get_header("Authorization") == f"Bearer {KEY}"
    assert KEY.encode() not in sent.data
    assert json.loads(sent.data) == {
        "model": "big-model",
        "messages": [
            {"role": "system", "content": "rules"},
            {"role": "user", "content": SECRET_TEXT},
        ],
    }


def test_thinking_can_be_turned_off_for_one_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = use(monkeypatch, http_error(503), GOOD)
    monkeypatch.setenv("AI_THINKING", "off")
    gateway.complete(make_request())
    first, second = (json.loads(sent.data) for sent in opener.requests)
    assert first["chat_template_kwargs"] == {"enable_thinking": False}
    assert "chat_template_kwargs" not in second


@pytest.mark.parametrize(
    "failure",
    [
        http_error(302),
        http_error(400),
        http_error(403),
        http_error(429),
        http_error(503),
        urllib.error.URLError(OSError("down")),
        TimeoutError(),
        RuntimeError("boom"),
        b"not json",
        {"unexpected": True},
        {"choices": []},
        reply(None),
        reply("  "),
        reply("Rest helps. If it gets worse", finish="length"),
        reply("", finish="content_filter"),
        reply("<think>never closed"),
    ],
)
def test_any_failure_goes_to_the_fallback_once(
    monkeypatch: pytest.MonkeyPatch, failure: Any
) -> None:
    opener = use(monkeypatch, failure, GOOD)
    assert gateway.complete(make_request()).provider == "fallback"
    assert hosts(opener) == ["primary", "fallback"]
    last = opener.requests[1]
    assert last.full_url == "https://fallback.example/openai/v1/chat/completions"
    assert json.loads(last.data)["model"] == "small-model"


def test_reasoning_written_into_the_answer_is_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    use(monkeypatch, reply("<think>private\nthoughts</think>\n\nHello [1]."))
    assert gateway.complete(make_request()).text == "Hello [1]."


def test_when_both_fail_development_uses_the_mock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = use(monkeypatch, http_error(500))
    assert gateway.complete(make_request()).provider == "mock"
    assert hosts(opener) == ["primary", "fallback"]


@pytest.mark.parametrize("mode", ["mock", "live"])
@pytest.mark.parametrize("env", ["production", "staging"])
def test_hosted_never_answers_from_the_mock(
    monkeypatch: pytest.MonkeyPatch, env: str, mode: str
) -> None:
    use(monkeypatch, http_error(400))
    monkeypatch.setenv("AI_PROVIDER", mode)
    monkeypatch.setenv("APP_ENV", env)
    with pytest.raises(AIUnavailableError):
        gateway.complete(make_request())
    assert answer("I have a mild headache").outcome == "unavailable"


@pytest.mark.parametrize("missing", ["AI_API_KEY", "AI_MODEL"])
def test_a_half_configured_primary_is_skipped_without_a_call(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    opener = use(monkeypatch, GOOD)
    monkeypatch.delenv(missing)
    assert gateway.complete(make_request()).provider == "fallback"
    assert hosts(opener) == ["fallback"]


def test_an_address_without_https_is_never_called(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = use(monkeypatch, GOOD, fallback=False)
    monkeypatch.setenv("AI_BASE_URL", "http://primary.example/v1")
    with pytest.raises(AIConfigError, match="https"):
        gateway.probe("primary", make_request())
    assert opener.requests == []


@pytest.mark.parametrize("fallback", [True, False])
def test_all_attempts_share_one_time_budget(
    monkeypatch: pytest.MonkeyPatch, fallback: bool
) -> None:
    given: list[float] = []

    class Slow:
        def __init__(self, slot: str) -> None:
            self.name = slot

        def is_configured(self) -> bool:
            return self.name == "primary" or fallback

        def complete(self, request: AIRequest) -> AIResponse:
            time.sleep(1.0)
            return AIResponse(text="late", provider=self.name)

    real_call = gateway._call

    def call(provider: Any, request: AIRequest, timeout: float) -> AIResponse:
        if provider.name != "mock":
            given.append(timeout)
        return real_call(provider, request, timeout)

    monkeypatch.setattr(gateway, "OpenAICompatProvider", Slow)
    monkeypatch.setattr(gateway, "_call", call)
    monkeypatch.setenv("AI_PROVIDER", "live")
    monkeypatch.setenv("AI_TIMEOUT_SECONDS", "0.3")
    start = time.monotonic()
    assert gateway.complete(make_request()).provider == "mock"
    assert time.monotonic() - start < 0.6
    assert len(given) == (2 if fallback else 1)
    assert sum(given) <= 0.31


def test_a_provider_that_keeps_failing_is_left_alone_for_a_while(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [1000.0]
    monkeypatch.setattr("app.ai.breaker.time.monotonic", lambda: clock[0])
    opener = use(monkeypatch, http_error(500), fallback=False)
    for _ in range(FAILURES_TO_OPEN + 2):
        gateway.complete(make_request())
    assert len(opener.requests) == FAILURES_TO_OPEN

    # After the pause one question tries again, and success closes it.
    clock[0] += 61
    opener.outcomes = [GOOD]
    assert gateway.complete(make_request()).provider == "primary"
    assert gateway.complete(make_request()).provider == "primary"


def test_a_failed_second_chance_starts_a_new_pause(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [1000.0]
    monkeypatch.setattr("app.ai.breaker.time.monotonic", lambda: clock[0])
    opener = use(monkeypatch, http_error(500), fallback=False)
    for _ in range(FAILURES_TO_OPEN):
        gateway.complete(make_request())
    clock[0] += 61
    gateway.complete(make_request())
    gateway.complete(make_request())
    assert len(opener.requests) == FAILURES_TO_OPEN + 1


def test_kill_switch_blocks_live_and_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = use(monkeypatch, GOOD)
    monkeypatch.setenv("AI_KILL_SWITCH", "true")
    with pytest.raises(AIDisabledError):
        gateway.complete(make_request())
    with pytest.raises(AIDisabledError):
        gateway.probe("primary", make_request())
    assert opener.requests == []


def test_probe_never_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = use(monkeypatch, http_error(500))
    with pytest.raises(AIProviderError, match="HTTP 500"):
        gateway.probe("primary", make_request())
    assert len(opener.requests) == 1


def test_logs_hold_no_key_or_question(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    use(monkeypatch, http_error(500))
    with caplog.at_level(logging.DEBUG):
        gateway.complete(make_request())
    assert "falling back to mock" in caplog.text
    assert KEY not in caplog.text
    assert SECRET_TEXT not in caplog.text


@pytest.mark.parametrize(
    ("text", "verified", "unverified"),
    [
        ("Rest helps [1]. Fluids help [1].", True, False),
        ("Rest helps [1]. Fluids help.", True, True),
        ("Rest helps\nFluids help [1].", True, True),
        ("Rest helps [1].", False, True),
    ],
)
def test_real_model_answer_unverified_unless_every_claim_cited(
    monkeypatch: pytest.MonkeyPatch, text: str, verified: bool, unverified: bool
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
    monkeypatch.setattr("app.ai.health_topics.search", lambda _: [reference])
    use(monkeypatch, reply("none"), reply("Fever"), reply(text))
    result = answer("I have a fever")
    assert result.outcome == "answered"
    assert result.unverified is unverified


def test_unsafe_real_model_output_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, reply("none"), reply("Fever"), reply("Take 500 mg [1]."))
    assert answer("I have a fever").outcome == "blocked"


def test_emergency_never_reaches_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = use(monkeypatch, GOOD)
    assert answer("I have chest pain").outcome == "escalated"
    assert opener.requests == []


def test_a_picture_goes_out_as_its_own_part(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = FakeOpener(GOOD)
    monkeypatch.setattr(http, "_opener", opener)
    monkeypatch.setenv("AI_BASE_URL", PRIMARY_URL)
    monkeypatch.setenv("AI_MODEL", "example-model")
    monkeypatch.setenv("AI_API_KEY", KEY)
    picture = "data:image/jpeg;base64,AAAA"
    messages = [
        Message(role="system", content="Read it."),
        Message(role="user", content="The report:", image=picture),
    ]
    gateway.probe("primary", AIRequest(task="lab_photo", messages=messages))
    sent = json.loads(opener.requests[0].data)["messages"]
    assert sent == [
        {"role": "system", "content": "Read it."},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "The report:"},
                {"type": "image_url", "image_url": {"url": picture}},
            ],
        },
    ]
