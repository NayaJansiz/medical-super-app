"""One page for the doctor: what the person said, and what to ask."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.ai import doctor_page, gateway
from app.ai.conversation import Turn
from app.ai.errors import AIProviderError
from app.ai.schemas import AIRequest, AIResponse
from app.modules.assistant import router as assistant_router
from app.modules.auth.roles import ALL_ROLES
from tests.conftest import MakeUser
from tests.helpers import audit_rows, login

URL = "/api/v1/assistant/doctor-page"
HISTORY = [
    {"question": "راسي عم يوجعني", "answer": "منذ متى؟"},
    {"question": "من 3 أيام، اتصل فيني 0933123456", "answer": "قد يكون التوتر [1]."},
]
REPLY = "STORY: وجع رأس منذ 3 أيام.\nASK: هل أحتاج إلى فحص؟"


@pytest.fixture(autouse=True)
def live(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    state: dict[str, Any] = {"reply": REPLY, "sent": []}

    def complete(request: AIRequest, budget: float) -> AIResponse | None:
        state["sent"].append(request)
        if state["reply"] is None:
            return None
        return AIResponse(text=state["reply"], provider="primary")

    monkeypatch.setattr(gateway, "_call_live", complete)
    monkeypatch.setenv("AI_PROVIDER", "live")
    assistant_router.reset_rate_limits()
    yield state
    assistant_router.reset_rate_limits()


@pytest.fixture
def patient(client: TestClient, make_user: MakeUser) -> TestClient:
    login(client, make_user("patient"))
    return client


def body(**changes: Any) -> dict[str, Any]:
    return {"history": HISTORY, "language": "ar", **changes}


def test_the_conversation_becomes_a_page(
    patient: TestClient, live: dict[str, Any]
) -> None:
    response = patient.post(URL, json=body())
    assert response.status_code == 200
    assert response.json() == {
        "story": ["وجع رأس منذ 3 أيام."],
        "questions": ["هل أحتاج إلى فحص؟"],
    }
    [request] = live["sent"]
    assert "Arabic" in request.messages[0].content
    sent = request.messages[1].content
    assert "راسي عم يوجعني" in sent
    assert "0933123456" not in sent


SAID = (Turn(question="I take 500 mg of iron, pain for 3 days", answer="Since 9?"),)


@pytest.mark.parametrize(
    "line",
    [
        "STORY: Pain for 4 days.",
        # Only the app said 9.
        "STORY: It began at 9.",
        "STORY: You have cancer.",
        "STORY: There is no need to see a doctor.",
        "STORY: " + "pain " * 80,
        "ASK: I should take 200 mg.",
        "ASK: Should I take 200 mg?",
        "ASK: Tell me about iron",
        "Here is your page:",
    ],
)
def test_a_line_that_the_person_did_not_say_is_left_out(line: str) -> None:
    page = doctor_page.read_page(f"{line}\nSTORY: Pain for 3 days.", SAID)
    assert page.story == ["Pain for 3 days."]
    assert page.questions == []


def test_an_amount_that_the_person_takes_may_stay() -> None:
    page = doctor_page.read_page("STORY: Takes 500 mg of iron.", SAID)
    assert page.story == ["Takes 500 mg of iron."]


def test_it_fits_on_one_page() -> None:
    reply = "\n".join(["STORY: Pain."] * 20 + ["ASK: Why?"] * 20)
    page = doctor_page.read_page(reply, SAID)
    assert len(page.story) == doctor_page.MAX_STORY
    assert len(page.questions) == doctor_page.MAX_QUESTIONS


def test_nothing_about_health_gives_an_empty_page() -> None:
    assert doctor_page.read_page("NONE", SAID).story == []


def test_a_reply_with_no_usable_line_is_an_error() -> None:
    with pytest.raises(AIProviderError):
        doctor_page.read_page("I cannot do that.", SAID)


@pytest.mark.parametrize("change", [{"history": []}, {"language": "fr"}])
def test_it_needs_a_conversation_and_a_known_language(
    patient: TestClient, live: dict[str, Any], change: dict[str, Any]
) -> None:
    assert patient.post(URL, json=body(**change)).status_code == 400
    assert live["sent"] == []


def test_without_a_model_it_says_so(patient: TestClient, live: dict[str, Any]) -> None:
    live["reply"] = None
    response = patient.post(URL, json=body())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ASSISTANT_UNAVAILABLE"


def test_it_counts_towards_the_daily_limit(
    patient: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_DAILY_LIMIT_PER_USER", "1")
    assert patient.post(URL, json=body()).status_code == 200
    response = patient.post(URL, json=body())
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "DAILY_LIMIT"


def test_it_is_logged_without_the_words(patient: TestClient, engine: Engine) -> None:
    patient.post(URL, json=body())
    [row] = [r for r in audit_rows(engine) if r.action == "assistant.doctor_page"]
    assert row.detail is None


@pytest.mark.parametrize("role", [role for role in ALL_ROLES if role != "patient"])
def test_only_patients(client: TestClient, make_user: MakeUser, role: str) -> None:
    login(client, make_user(role))
    assert client.post(URL, json=body()).status_code == 403


def test_it_needs_a_login(client: TestClient) -> None:
    assert client.post(URL, json=body()).status_code == 401
