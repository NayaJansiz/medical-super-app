"""The assistant prepares a step; only the person's own tap carries it out."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.ai import actions, gateway
from app.ai.errors import AIProviderError
from app.ai.schemas import AIRequest, AIResponse
from app.modules.assistant import router as assistant_router
from app.modules.auth.roles import ALL_ROLES
from tests.conftest import MakeUser
from tests.helpers import audit_rows, in_days, login

CHAT = "/api/v1/assistant/chat"
READINGS = "/api/v1/patients/me/readings"


@pytest.fixture(autouse=True)
def replies(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, str]]:
    """What a live model replies to each task. `prompt` is the last search prompt."""
    texts = {"emergency_check": "none", "assistant": "Rest helps [1]."}

    def complete(request: AIRequest, budget: float) -> AIResponse:
        if request.task == "search_terms":
            texts["prompt"] = request.messages[0].content
        return AIResponse(text=texts[request.task], provider="primary")

    monkeypatch.setattr(gateway, "_call_live", complete)
    monkeypatch.setenv("AI_PROVIDER", "live")
    assistant_router.reset_rate_limits()
    yield texts
    assistant_router.reset_rate_limits()


@pytest.fixture
def patient(client: TestClient, make_user: MakeUser) -> TestClient:
    login(client, make_user("patient"))
    return client


def ask(
    client: TestClient, question: str, history: list[dict[str, str]] | None = None
) -> dict[str, Any]:
    response = client.post(CHAT, json={"question": question, "history": history or []})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


@pytest.mark.parametrize(
    ("question", "reply", "kind", "value", "diastolic"),
    [
        (
            "سجللي ضغطي هلق 135 على 85",
            "do: save pressure 135/85",
            "blood_pressure",
            135,
            85,
        ),
        ("سجل ضغطي ١٣٥/٨٥", "do: save pressure 135/85", "blood_pressure", 135, 85),
        # Many people here say it in centimetres.
        ("سجل ضغطي 13 على 8", "do: save pressure 13/8", "blood_pressure", 130, 80),
        ("ضغطي 13.5 على 8 سجله", "do: save pressure 13.5/8", "blood_pressure", 135, 80),
        ("save my sugar 110", "DO: save sugar 110.", "blood_sugar", 110, None),
        ("سجل وزني 70,5", "do: save weight 70.5", "weight", 70.5, None),
    ],
)
def test_a_reading_is_prepared_and_not_saved(
    patient: TestClient,
    replies: dict[str, str],
    question: str,
    reply: str,
    kind: str,
    value: float,
    diastolic: float | None,
) -> None:
    replies["search_terms"] = reply
    body = ask(patient, question)
    assert body["outcome"] == "action"
    assert body["action"] == {
        "type": "save_reading",
        "kind": kind,
        "value": value,
        "diastolic": diastolic,
    }
    assert patient.get(READINGS).json() == []


@pytest.mark.parametrize(
    ("question", "reply"),
    [
        ("سجل ضغطي", "do: save pressure"),
        # The model made up or changed a number.
        ("سجل ضغطي 135", "do: save pressure 135/85"),
        ("save my pressure 153/85", "do: save pressure 135/85"),
        ("save my sugar 7", "do: save sugar 7"),
        ("save my sugar 25 mmol", "do: save sugar 25"),
        ("save my weight 154 pounds", "do: save weight 154"),
        ("save my pressure 85/135", "do: save pressure 85/135"),
    ],
)
def test_it_asks_when_the_numbers_are_not_clear(
    patient: TestClient, replies: dict[str, str], question: str, reply: str
) -> None:
    replies["search_terms"] = reply
    body = ask(patient, question)
    assert body["outcome"] == "asked"
    assert body["action"] is None


def test_the_numbers_can_come_from_the_question_before(
    patient: TestClient, replies: dict[str, str]
) -> None:
    replies["search_terms"] = "do: save pressure 140/85"
    earlier = [{"question": "سجل ضغطي 135 على 85", "answer": "تمام"}]
    assert ask(patient, "لا، 140", earlier)["action"]["value"] == 140
    # What "the app said" comes from the browser, so it is no evidence.
    earlier = [{"question": "سجل ضغطي", "answer": "140/85"}]
    assert ask(patient, "اي", earlier)["outcome"] == "asked"


@pytest.mark.parametrize("page", ["card", "readings", "visits"])
def test_it_opens_a_page(
    patient: TestClient, replies: dict[str, str], page: str
) -> None:
    replies["search_terms"] = f"do: open {page}"
    assert ask(patient, "افتحلي ياها")["action"] == {"type": "open_page", "page": page}


@pytest.mark.parametrize("reply", ["do: delete everything", "do:", "do: open admin"])
def test_any_other_command_is_refused(reply: str) -> None:
    with pytest.raises(AIProviderError):
        actions.read(reply, ("x",))


def test_an_emergency_comes_before_any_action(
    patient: TestClient, replies: dict[str, str]
) -> None:
    replies["search_terms"] = "do: save pressure 190/125"
    body = ask(patient, "سجل ضغطي 190 على 125 وعندي ألم بالصدر")
    assert body["outcome"] == "escalated"
    assert body["action"] is None


@pytest.mark.parametrize("role", [role for role in ALL_ROLES if role != "patient"])
def test_only_a_patient_gets_actions(
    client: TestClient, make_user: MakeUser, replies: dict[str, str], role: str
) -> None:
    login(client, make_user(role))
    replies["search_terms"] = "do: open card"
    body = ask(client, "open my card")
    assert body["outcome"] == "no_reference"
    assert body["action"] is None
    assert "do:" not in replies["prompt"]


def test_the_log_says_what_was_prepared_without_the_numbers(
    patient: TestClient, replies: dict[str, str], engine: Engine
) -> None:
    replies["search_terms"] = "do: save pressure 135/85"
    ask(patient, "سجل 135 على 85")
    [row] = [r for r in audit_rows(engine) if r.action == "assistant.chat"]
    assert row.detail == "action:save_reading"


def add_doctor(
    client: TestClient, make_user: MakeUser, name: str, specialty: str, days: list[int]
) -> None:
    doctor = make_user("doctor", email=f"{name.lower()}@example.com", full_name=name)
    login(client, doctor)
    saved = client.put("/api/v1/doctors/me/profile", json={"specialty": specialty})
    assert saved.status_code == 200
    for day in days:
        slot = {"starts_at": in_days(day), "ends_at": in_days(day + 1 / 48)}
        assert client.post("/api/v1/doctors/me/slots", json=slot).status_code == 201


@pytest.fixture
def clinic(client: TestClient, make_user: MakeUser) -> TestClient:
    add_doctor(client, make_user, "Samer", "Cardiology", [4, 2])
    add_doctor(client, make_user, "Lina", "أمراض القلب", [3])
    add_doctor(client, make_user, "Rami", "Dermatology", [1, 5, 6, 7])
    login(client, make_user("patient"))
    return client


def names(body: dict[str, Any]) -> list[str]:
    return [visit["doctor_name"] for visit in body["action"]["visits"]]


@pytest.mark.parametrize(
    ("question", "reply", "found"),
    [
        # The soonest first, and a specialty in either language.
        ("بدي دكتور قلب", "do: doctor cardiology, قلبية", ["Samer", "Lina", "Samer"]),
        ("book me a doctor", "do: doctor", ["Rami", "Samer", "Lina"]),
        ("book me with Dr Lina", "do: doctor", ["Lina"]),
        ("بدي دكتور عيون", "do: doctor ophthalmology, عيون", []),
    ],
)
def test_it_finds_free_visits(
    clinic: TestClient,
    replies: dict[str, str],
    question: str,
    reply: str,
    found: list[str],
) -> None:
    replies["search_terms"] = reply
    body = ask(clinic, question)
    assert body["action"]["type"] == "book_visit"
    assert names(body) == found
    assert clinic.get("/api/v1/appointments").json() == []


def test_a_booked_visit_is_not_offered_again(
    clinic: TestClient, replies: dict[str, str]
) -> None:
    clinic.put("/api/v1/patients/me/profile", json={"allergies": "none"})
    replies["search_terms"] = "do: doctor"
    question = "book me with Lina"
    [visit] = ask(clinic, question)["action"]["visits"]
    booked = clinic.post("/api/v1/appointments", json={"slot_id": visit["slot_id"]})
    assert booked.status_code == 201
    assert names(ask(clinic, question)) == []


def test_the_demo_without_a_model_can_do_it_too(
    patient: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_PROVIDER", "mock")
    for question, kind in (
        ("سجل ضغطي 135 على 85", "save_reading"),
        ("save my sugar 110", "save_reading"),
        ("احجزلي دكتور", "book_visit"),
        ("افتح بطاقتي", "open_page"),
    ):
        assert ask(patient, question)["action"]["type"] == kind
    assert ask(patient, "I have a fever")["action"] is None
