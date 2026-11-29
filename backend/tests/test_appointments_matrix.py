"""Authorization matrix for the appointment endpoints: every role, every endpoint."""

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine

from app.modules.auth.roles import ALL_ROLES
from tests.care_helpers import (
    APPOINTMENTS_URL,
    add_slot,
    book_slot,
    save_doctor_profile,
)
from tests.conftest import MakeUser
from tests.helpers import create_profile, login
from tests.test_appointments import set_status

# endpoint -> {role: expected status}. Every other role must get 403.
EXPECTED: dict[str, dict[str, int]] = {
    "book": {"patient": 201},
    "list": {"patient": 200, "doctor": 200},
    "read": {"patient": 200, "doctor": 200},
    "confirm": {"doctor": 200},
    "complete": {"doctor": 200},
    "cancel": {"patient": 200, "doctor": 200},
}


def call(
    client: TestClient, key: str, appointment_id: str, spare_slot: str
) -> Response:
    url = f"{APPOINTMENTS_URL}/{appointment_id}"
    calls: dict[str, Callable[[], Response]] = {
        "book": lambda: client.post(APPOINTMENTS_URL, json={"slot_id": spare_slot}),
        "list": lambda: client.get(APPOINTMENTS_URL),
        "read": lambda: client.get(url),
        "confirm": lambda: client.post(f"{url}/confirm"),
        "complete": lambda: client.post(f"{url}/complete"),
        "cancel": lambda: client.post(f"{url}/cancel"),
    }
    return calls[key]()


@pytest.mark.parametrize("key", list(EXPECTED))
@pytest.mark.parametrize("role", ALL_ROLES)
def test_role_by_endpoint_matrix(
    client: TestClient, make_user: MakeUser, engine: Engine, role: str, key: str
) -> None:
    doctor = make_user("doctor", email="d@test.example")
    patient = make_user("patient", email="p@test.example")
    login(client, doctor)
    save_doctor_profile(client)
    booked_slot = add_slot(client, 24)
    spare_slot = add_slot(client, 48)
    login(client, patient)
    create_profile(client)
    appointment_id = book_slot(client, booked_slot)
    if key == "complete":
        set_status(engine, appointment_id, "confirmed")  # complete needs confirmed
    actor = {"doctor": doctor, "patient": patient}.get(role) or make_user(
        role, email=f"{role}@actor.example"
    )
    login(client, actor)
    response = call(client, key, appointment_id, spare_slot)
    expected = EXPECTED[key].get(role, 403)
    assert response.status_code == expected, (role, key, response.text)
    if expected == 403:
        assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("key", list(EXPECTED))
def test_everything_requires_login(client: TestClient, key: str) -> None:
    response = call(client, key, str(uuid.uuid4()), str(uuid.uuid4()))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"
