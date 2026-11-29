"""Authorization matrix for the doctor and slot endpoints."""

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from app.modules.auth.roles import ALL_ROLES
from tests.care_helpers import (
    DOCTOR_PROFILE_URL,
    DOCTORS_URL,
    MY_SLOTS_URL,
    add_slot,
    save_doctor_profile,
    slot_body,
)
from tests.conftest import MakeUser
from tests.helpers import login

# endpoint key -> the one role that may call it. Every other role gets 403.
ALLOWED: dict[str, str] = {
    "profile_get": "doctor",
    "profile_put": "doctor",
    "slots_get": "doctor",
    "slots_post": "doctor",
    "slots_delete": "doctor",
    "doctors_list": "patient",
    "open_slots": "patient",
}


def call(client: TestClient, key: str, doctor_id: str, slot_id: str) -> Response:
    calls: dict[str, Callable[[], Response]] = {
        "profile_get": lambda: client.get(DOCTOR_PROFILE_URL),
        "profile_put": lambda: client.put(
            DOCTOR_PROFILE_URL, json={"specialty": "Cardiology"}
        ),
        "slots_get": lambda: client.get(MY_SLOTS_URL),
        "slots_post": lambda: client.post(MY_SLOTS_URL, json=slot_body(72, 30)),
        "slots_delete": lambda: client.delete(f"{MY_SLOTS_URL}/{slot_id}"),
        "doctors_list": lambda: client.get(DOCTORS_URL),
        "open_slots": lambda: client.get(f"{DOCTORS_URL}/{doctor_id}/slots"),
    }
    return calls[key]()


@pytest.mark.parametrize("key", list(ALLOWED))
@pytest.mark.parametrize("role", ALL_ROLES)
def test_role_by_endpoint_matrix(
    client: TestClient, make_user: MakeUser, role: str, key: str
) -> None:
    # The doctor under test owns a profile and one slot.
    if role == "doctor":
        actor = make_user("doctor", email="actor-doctor@test.example")
    else:
        owner = make_user("doctor", email="owner-doctor@test.example")
        actor = make_user(role, email=f"actor-{role}@test.example")
    if role == "doctor":
        login(client, actor)
        doctor_id = save_doctor_profile(client)
        slot_id = add_slot(client, 24)
    else:
        login(client, owner)
        doctor_id = save_doctor_profile(client)
        slot_id = add_slot(client, 24)
    login(client, actor)
    response = call(client, key, doctor_id, slot_id)
    if role == ALLOWED[key]:
        assert response.status_code in (200, 201, 204), (role, key, response.text)
    else:
        assert response.status_code == 403, (role, key, response.status_code)
        assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("key", list(ALLOWED))
def test_everything_requires_login(client: TestClient, key: str) -> None:
    response = call(client, key, str(uuid.uuid4()), str(uuid.uuid4()))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"
