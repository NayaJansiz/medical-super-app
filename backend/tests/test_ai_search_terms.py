"""A model turns the question, in any dialect, into English medical terms."""

import pytest

from app.ai import gateway, search_terms
from app.ai.assistant import answer
from app.ai.errors import AIProviderError, AIUnavailableError
from app.ai.schemas import AIRequest, AIResponse


class Live:
    """Stands in for the real provider, one reply for each task."""

    replies: dict[str, str] = {}
    second_answer: str | None = None
    asked: list[AIRequest] = []

    def __init__(self, slot: str) -> None:
        self.name = slot

    def is_configured(self) -> bool:
        return self.name == "primary"

    def complete(self, request: AIRequest) -> AIResponse:
        type(self).asked.append(request)
        answers = [r for r in self.asked if r.task == "assistant"]
        if len(answers) == 2 and self.second_answer:
            return AIResponse(text=self.second_answer, provider=self.name)
        return AIResponse(text=self.replies[request.task], provider=self.name)


@pytest.fixture
def live(monkeypatch: pytest.MonkeyPatch) -> type[Live]:
    monkeypatch.setenv("AI_PROVIDER", "live")
    monkeypatch.setattr(gateway, "OpenAICompatProvider", Live)
    Live.asked = []
    Live.second_answer = None
    Live.replies = {
        "emergency_check": "none",
        "search_terms": "High blood pressure, hypertension",
        "assistant": "Eating less salt helps [1].",
    }
    return Live


@pytest.mark.parametrize(
    ("reply", "terms"),
    [
        ("Asthma, Wheezing", ["Asthma", "Wheezing"]),
        ("1. Asthma\n2. Wheezing.", ["Asthma", "Wheezing"]),
        ("none", []),
        ("None.", []),
        ("a, b, c, d, e, f", ["a", "b", "c", "d"]),
    ],
)
def test_read_terms(reply: str, terms: list[str]) -> None:
    assert search_terms.read_terms(reply) == terms


def test_a_long_reply_is_not_a_list_of_terms() -> None:
    with pytest.raises(AIProviderError):
        search_terms.read_terms("You should drink water and rest. " * 20)


def test_the_mock_never_stands_in_for_a_real_provider(
    monkeypatch: pytest.MonkeyPatch, live: type[Live]
) -> None:
    def broken(self: Live, request: AIRequest) -> AIResponse:
        raise AIProviderError("down")

    monkeypatch.setattr(Live, "complete", broken)
    with pytest.raises(AIUnavailableError):
        search_terms.find("question", 5)


def test_a_dialect_question_is_answered_from_medlineplus(live: type[Live]) -> None:
    result = answer("ضغطي عطول طالع شو بعمل")
    assert result.outcome == "answered"
    assert result.unverified is True
    [source] = result.citations
    assert source.title == "High Blood Pressure"
    assert source.source == "MedlinePlus, National Library of Medicine"
    assert source.url is not None
    assert source.url.startswith("https://medlineplus.gov/languages/")
    tasks = [request.task for request in live.asked]
    assert tasks == ["emergency_check", "search_terms", "assistant"]


def test_an_english_question_links_to_the_english_page(live: type[Live]) -> None:
    [source] = answer("my pressure is always up").citations
    assert source.url == "https://medlineplus.gov/highbloodpressure.html"


def test_only_the_sources_the_answer_used_are_listed(live: type[Live]) -> None:
    live.replies["assistant"] = "Less salt helps [2]. Moving helps [2]."
    assert [c.number for c in answer("my pressure is up").citations] == [2]


def test_an_emergency_is_never_searched(live: type[Live]) -> None:
    live.replies["emergency_check"] = "medical"
    assert answer("something is very wrong").outcome == "escalated"
    assert [request.task for request in live.asked] == ["emergency_check"]


def test_a_question_that_is_not_about_health_is_not_answered(live: type[Live]) -> None:
    live.replies["search_terms"] = "none"
    assert answer("what is the capital of France").outcome == "no_reference"
    assert "assistant" not in [request.task for request in live.asked]


def test_the_model_can_say_that_the_sources_do_not_cover_it(live: type[Live]) -> None:
    live.replies["assistant"] = "NOT_COVERED"
    result = answer("my pressure is up")
    assert result.outcome == "no_reference"
    assert "NOT_COVERED" not in result.text


def test_the_search_sees_no_personal_details(live: type[Live]) -> None:
    answer("I am Naya, call 0933123456, my pressure is up", names=("Naya",))
    for request in live.asked:
        assert "0933123456" not in request.messages[-1].content
        assert "Naya" not in request.messages[-1].content


def test_the_answer_model_is_told_what_the_dialect_words_mean(
    live: type[Live],
) -> None:
    answer("ضغطي عطول طالع")
    assert "High blood pressure, hypertension" in live.asked[-1].messages[1].content


@pytest.mark.parametrize("cited", ["[1, 2]", "[1، 2]", "[١، ٢]", "[1][2]"])
def test_sources_can_be_cited_together(live: type[Live], cited: str) -> None:
    live.replies["assistant"] = f"Less salt helps {cited}."
    result = answer("my pressure is up")
    assert result.outcome == "answered"
    assert [c.number for c in result.citations] == [1, 2]
    assert "[1] [2]" in result.text or "[1][2]" in result.text


def test_an_unsafe_answer_gets_one_more_try(live: type[Live]) -> None:
    live.replies["assistant"] = "Take 500 mg [1]."
    live.second_answer = "Ask a pharmacist about the amount [1]."
    result = answer("my pressure is up")
    assert result.outcome == "answered"
    assert "500" not in result.text
    assert [r.task for r in live.asked].count("assistant") == 2


def test_a_second_unsafe_answer_is_hidden(live: type[Live]) -> None:
    live.replies["assistant"] = "Take 500 mg [1]."
    result = answer("my pressure is up")
    assert result.outcome == "blocked"
    assert "500" not in result.text
    assert [r.task for r in live.asked].count("assistant") == 2


def test_a_failed_second_try_stays_blocked(
    live: type[Live], monkeypatch: pytest.MonkeyPatch
) -> None:
    live.replies["assistant"] = "Take 500 mg [1]."
    real = gateway.complete

    def complete(request: AIRequest, timeout: float | None = None) -> AIResponse:
        if len(request.messages) > 2:
            raise AIUnavailableError("down")
        return real(request, timeout)

    monkeypatch.setattr(gateway, "complete", complete)
    assert answer("my pressure is up").outcome == "blocked"
