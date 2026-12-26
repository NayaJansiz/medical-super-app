"""H2: registration is not open when hosted, and accounts are synthetic."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.startup import startup_problems
from app.modules.auth import registration
from app.modules.auth.models import User
from tests.conftest import PASSWORD

REGISTER = "/api/v1/auth/register"
INFO = "/api/v1/auth/registration"
CODE = "synthetic-people-only"


@pytest.fixture(autouse=True)
def clean(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)


def body(n: int = 0, **extra: str) -> dict[str, str]:
    return {
        "email": f"person{n}@test.example",
        "password": PASSWORD,
        "full_name": "Person",
        "role": "patient",
        **extra,
    }


def error_code(client: TestClient, payload: dict[str, str]) -> tuple[int, str]:
    response = client.post(REGISTER, json=payload)
    return response.status_code, response.json()["error"]["code"]


@pytest.mark.parametrize("env", ["production", "staging"])
def test_hosted_default_without_a_code_is_closed(
    client: TestClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, env: str
) -> None:
    monkeypatch.setenv("APP_ENV", env)
    assert client.get(INFO).json() == {"mode": "closed"}
    assert error_code(client, body()) == (403, "REGISTRATION_CLOSED")
    with Session(engine) as session:
        assert session.scalar(select(User)) is None


def test_hosted_invite_needs_the_right_code_and_is_synthetic(
    client: TestClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("REGISTRATION_INVITE_CODE", CODE)
    assert client.get(INFO).json() == {"mode": "invite"}
    assert error_code(client, body()) == (403, "INVITE_REQUIRED")
    wrong = body(invite_code="رمز خاطئ")
    assert error_code(client, wrong) == (403, "INVITE_REQUIRED")
    assert client.post(REGISTER, json=body(invite_code=f" {CODE} ")).status_code == 201
    with Session(engine) as session:
        users = list(session.scalars(select(User)))
        assert [u.is_synthetic for u in users] == [True]


@pytest.mark.parametrize(
    ("mode", "code"), [("invite", "short"), ("invite", ""), ("oepn", CODE)]
)
def test_unsafe_settings_mean_closed(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, mode: str, code: str
) -> None:
    monkeypatch.setenv("REGISTRATION_MODE", mode)
    monkeypatch.setenv("REGISTRATION_INVITE_CODE", code)
    assert error_code(client, body(invite_code=code)) == (403, "REGISTRATION_CLOSED")


def test_hosted_open_needs_no_code_and_is_still_synthetic(
    client: TestClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("REGISTRATION_MODE", "open")
    assert client.get(INFO).json() == {"mode": "open"}
    assert client.post(REGISTER, json=body()).status_code == 201
    with Session(engine) as session:
        assert [u.is_synthetic for u in session.scalars(select(User))] == [True]


def test_open_is_the_local_default(client: TestClient) -> None:
    assert client.get(INFO).json() == {"mode": "open"}
    assert client.post(REGISTER, json=body()).status_code == 201


def test_startup_refuses_an_unknown_mode() -> None:
    env = {"APP_ENV": "test", "DATABASE_URL": "x"}
    assert startup_problems(env) == []
    assert startup_problems({**env, "REGISTRATION_MODE": "oepn"})


def test_registration_attempts_are_limited(client: TestClient) -> None:
    for n in range(registration.MAX_ATTEMPTS_PER_ADDRESS):
        assert client.post(REGISTER, json=body(n)).status_code == 201
    assert error_code(client, body(99)) == (429, "RATE_LIMITED")


def test_a_demo_doctor_can_sign_up_and_is_synthetic(
    client: TestClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("REGISTRATION_MODE", "open")
    response = client.post(REGISTER, json=body(role="doctor"))
    assert response.status_code == 201
    assert response.json()["role"] == "doctor"
    with Session(engine) as session:
        users = list(session.scalars(select(User)))
        assert [(u.role, u.is_synthetic) for u in users] == [("doctor", True)]


def test_a_real_hosted_account_cannot_choose_doctor(
    client: TestClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What happens on the day Gate G3 allows real accounts."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setattr(registration, "check_allowed", lambda _code: False)
    assert error_code(client, body(role="doctor")) == (403, "ROLE_NOT_ALLOWED")
    assert client.post(REGISTER, json=body()).status_code == 201
    with Session(engine) as session:
        assert [u.role for u in session.scalars(select(User))] == ["patient"]
