from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.modules.assistant import router as assistant_router
from app.modules.auth.roles import ALL_ROLES
from tests.conftest import MakeUser
from tests.helpers import audit_rows, login

URL = "/api/v1/assistant/chat"


@pytest.fixture(autouse=True)
def clean(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for var in ("AI_PROVIDER", "AI_KILL_SWITCH", "AI_TIMEOUT_SECONDS"):
        monkeypatch.delenv(var, raising=False)
    assistant_router.reset_rate_limits()
    yield
    assistant_router.reset_rate_limits()


def test_anonymous_is_rejected(client: TestClient) -> None:
    assert client.post(URL, json={"question": "I have a fever"}).status_code == 401


@pytest.mark.parametrize("role", ALL_ROLES)
def test_every_logged_in_role_can_ask(
    client: TestClient, make_user: MakeUser, role: str
) -> None:
    login(client, make_user(role))
    response = client.post(URL, json={"question": "I have a mild headache"})
    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "answered"
    assert body["unverified"] is True
    assert body["citations"][0]["id"] == "headache"
    assert set(body) == {
        "outcome",
        "text",
        "language",
        "citations",
        "unverified",
        "emergency_categories",
        "used_record",
        "action",
    }


def test_emergency_is_escalated_with_no_citations(
    client: TestClient, make_user: MakeUser
) -> None:
    login(client, make_user("patient"))
    body = client.post(URL, json={"question": "I have chest pain"}).json()
    assert body["outcome"] == "escalated"
    assert body["emergency_categories"] == ["chest_pain"]
    assert body["citations"] == []


def test_arabic_question(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("patient"))
    body = client.post(URL, json={"question": "ألم في الصدر"}).json()
    assert body["outcome"] == "escalated"
    assert body["language"] == "ar"


def test_unknown_topic_says_i_dont_know(
    client: TestClient, make_user: MakeUser
) -> None:
    login(client, make_user("patient"))
    body = client.post(URL, json={"question": "What is the capital of France?"}).json()
    assert body["outcome"] == "no_reference"


def test_kill_switch_returns_unavailable(
    client: TestClient, make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_KILL_SWITCH", "true")
    login(client, make_user("patient"))
    body = client.post(URL, json={"question": "I have a fever"}).json()
    assert body["outcome"] == "unavailable"


@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
def test_bad_question_is_rejected(
    client: TestClient, make_user: MakeUser, question: str
) -> None:
    login(client, make_user("patient"))
    response = client.post(URL, json={"question": question})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_missing_question_is_rejected(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("patient"))
    assert client.post(URL, json={}).status_code == 400


def test_each_call_is_audited_without_the_question(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    login(client, make_user("patient"))
    secret = "my secret worry: I have chest pain"
    client.post(URL, json={"question": secret})
    client.post(URL, json={"question": "I have a fever"})
    rows = [r for r in audit_rows(engine) if r.action == "assistant.chat"]
    assert [r.detail for r in rows] == ["escalated:chest_pain", "answered"]
    assert all(r.patient_id is None and r.outcome == "success" for r in rows)
    assert all("secret" not in (r.detail or "") for r in rows)


def test_assistant_calls_do_not_appear_in_patient_access_log(
    client: TestClient, make_user: MakeUser
) -> None:
    patient = make_user("patient")
    login(client, patient)
    client.post(URL, json={"question": "I have a fever"})
    assert client.get("/api/v1/audit-logs/me").json() == []


def test_rate_limit_is_per_user(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("patient"))
    for _ in range(assistant_router.RATE_LIMIT_CALLS):
        assert client.post(URL, json={"question": "I have a fever"}).status_code == 200
    blocked = client.post(URL, json={"question": "I have a fever"})
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    client.post("/api/v1/auth/logout")
    login(client, make_user("doctor"))
    assert client.post(URL, json={"question": "I have a fever"}).status_code == 200


def test_the_users_name_is_removed_before_a_model_sees_it(
    client: TestClient, make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        "app.ai.assistant.redact",
        lambda text, names: seen.append(names) or text,
    )
    login(client, make_user("patient"))
    client.post(URL, json={"question": "I have a fever"})
    assert seen == [("Test patient",)]


def test_status_needs_a_login_and_follows_the_settings(
    client: TestClient, make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    status = "/api/v1/assistant/status"
    assert client.get(status).status_code == 401
    login(client, make_user("patient"))
    assert client.get(status).json() == {"available": True}
    monkeypatch.setenv("AI_PROVIDER", "nonsense")
    assert client.get(status).json() == {"available": False}


def test_the_conversation_can_be_sent_along(
    client: TestClient, make_user: MakeUser
) -> None:
    login(client, make_user("patient"))
    history = [{"question": "I have a fever", "answer": "Rest [1]."}]
    body = {"question": "and what else?", "history": history}
    response = client.post(URL, json=body)
    assert response.json()["citations"][0]["id"] == "fever"


@pytest.mark.parametrize(
    "history",
    [
        [{"question": "q", "answer": "a"}] * 21,
        [{"question": "q" * 1001, "answer": "a"}],
        [{"question": "q", "answer": "a" * 8001}],
        [{"question": "q"}],
    ],
)
def test_a_conversation_has_limits(
    client: TestClient, make_user: MakeUser, history: list[dict[str, str]]
) -> None:
    login(client, make_user("patient"))
    response = client.post(URL, json={"question": "q", "history": history})
    assert response.status_code == 400
