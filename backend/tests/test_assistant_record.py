"""The assistant reads a patient's own record only when they turned it on."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.ai import gateway
from app.ai.schemas import AIRequest, AIResponse
from app.modules.assistant import router as assistant_router
from app.modules.auth.roles import ALL_ROLES
from tests.conftest import MakeUser
from tests.helpers import audit_rows, login

CHAT = "/api/v1/assistant/chat"
ACCESS = "/api/v1/assistant/record-access"
ME = "/api/v1/patients/me"
PROFILE = {
    "allergies": "Penicillin, told to Test patient by phone 0933123456",
    "medication_history": "Metformin",
    "medical_history": "Type 2 diabetes",
    "surgeries": None,
}


@pytest.fixture(autouse=True)
def live(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, AIRequest]]:
    """A live provider. Yields the last request of each task."""
    sent: dict[str, AIRequest] = {}
    replies = {"emergency_check": "none", "search_terms": "Fever"}

    def complete(request: AIRequest, budget: float) -> AIResponse:
        sent[request.task] = request
        text = replies.get(request.task, "Rest helps [1].")
        return AIResponse(text=text, provider="primary")

    monkeypatch.setattr(gateway, "_call_live", complete)
    monkeypatch.setenv("AI_PROVIDER", "live")
    assistant_router.reset_rate_limits()
    yield sent
    assistant_router.reset_rate_limits()


@pytest.fixture
def patient(client: TestClient, make_user: MakeUser) -> TestClient:
    login(client, make_user("patient"))
    assert client.put(f"{ME}/profile", json=PROFILE).status_code == 200
    return client


def ask(client: TestClient) -> dict[str, object]:
    response = client.post(CHAT, json={"question": "I have a fever"})
    assert response.status_code == 200
    body: dict[str, object] = response.json()
    return body


def everything(sent: dict[str, AIRequest]) -> str:
    return "\n".join(m.content for r in sent.values() for m in r.messages)


def test_it_is_off_until_the_patient_turns_it_on(
    patient: TestClient, live: dict[str, AIRequest]
) -> None:
    assert patient.get(ACCESS).json() == {"allowed": False}
    assert ask(patient)["used_record"] is False
    assert "Penicillin" not in everything(live)


def test_when_on_only_the_answer_step_gets_it_without_personal_details(
    patient: TestClient, live: dict[str, AIRequest]
) -> None:
    now = "2026-12-30T08:00:00Z"
    reading = {
        "kind": "blood_pressure",
        "value": 150,
        "diastolic": 95,
        "measured_at": now,
    }
    assert patient.post(f"{ME}/readings", json=reading).status_code == 201
    assert patient.put(ACCESS, json={"allowed": True}).json() == {"allowed": True}
    assert ask(patient)["used_record"] is True

    sent = live["assistant"].messages[1].content
    for known in ("Penicillin", "Metformin", "Type 2 diabetes", "150/95"):
        assert known in sent
    for private in ("0933123456", "Test patient"):
        assert private not in everything(live)
    for task in ("emergency_check", "search_terms"):
        assert "Penicillin" not in live[task].messages[1].content


def test_turning_it_off_works_at_once(
    patient: TestClient, live: dict[str, AIRequest]
) -> None:
    for allowed in (True, True, False, False):
        response = patient.put(ACCESS, json={"allowed": allowed})
        assert response.json() == {"allowed": allowed}
    assert ask(patient)["used_record"] is False
    assert "Penicillin" not in everything(live)


def test_every_change_and_every_reading_is_in_the_access_log(
    patient: TestClient, engine: Engine
) -> None:
    patient.put(ACCESS, json={"allowed": True})
    ask(patient)
    patient.put(ACCESS, json={"allowed": False})
    ask(patient)
    log = patient.get("/api/v1/audit-logs/me").json()
    actions = [e["action"] for e in log if e["action"].startswith("assistant.")]
    assert sorted(actions) == [
        "assistant.allow_record",
        "assistant.read_record",
        "assistant.stop_record",
    ]


def test_an_emergency_does_not_read_the_record(
    patient: TestClient, engine: Engine
) -> None:
    patient.put(ACCESS, json={"allowed": True})
    body = patient.post(CHAT, json={"question": "I can't breathe"}).json()
    assert body["outcome"] == "escalated"
    assert body["used_record"] is False
    assert "assistant.read_record" not in [r.action for r in audit_rows(engine)]


def test_a_patient_without_a_profile_is_told_to_make_one(
    client: TestClient, make_user: MakeUser
) -> None:
    login(client, make_user("patient"))
    assert client.get(ACCESS).json() == {"allowed": False}
    response = client.put(ACCESS, json={"allowed": True})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PROFILE_REQUIRED"


@pytest.mark.parametrize("role", [role for role in ALL_ROLES if role != "patient"])
def test_only_patients_have_this_choice(
    client: TestClient, make_user: MakeUser, role: str
) -> None:
    login(client, make_user(role))
    assert client.get(ACCESS).status_code == 403
    assert client.put(ACCESS, json={"allowed": True}).status_code == 403
    assert ask(client)["used_record"] is False


def test_the_choice_needs_a_login(client: TestClient) -> None:
    assert client.get(ACCESS).status_code == 401
    assert client.put(ACCESS, json={"allowed": True}).status_code == 401


def test_one_patients_choice_never_opens_another_record(
    patient: TestClient, make_user: MakeUser, live: dict[str, AIRequest]
) -> None:
    patient.put(ACCESS, json={"allowed": True})
    login(patient, make_user("patient", email="second@example.com"))
    assert patient.get(ACCESS).json() == {"allowed": False}
    assert ask(patient)["used_record"] is False
    assert "Penicillin" not in everything(live)
