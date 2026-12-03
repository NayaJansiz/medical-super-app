"""Authorization matrix for the lab endpoints: every role, every endpoint."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine

from app.modules.auth.roles import ALL_ROLES
from tests.conftest import MakeUser
from tests.helpers import login
from tests.lab_helpers import (
    ENTERED,
    MINE,
    RESULTS,
    TESTS,
    World,
    confirm_url,
    patient_results_url,
    result_body,
)

ALLOWED = {
    "tests": {"patient", "doctor", "lab_staff", "super_admin"},
    "enter": {"lab_staff"},
    "entered": {"lab_staff"},
    "confirm": {"lab_staff", "super_admin"},
    "mine": {"patient"},
    "by_patient": {"patient", "doctor"},
}


def call(client: TestClient, key: str, world: World, result_id: str) -> Response:
    calls: dict[str, Callable[[], Response]] = {
        "tests": lambda: client.get(TESTS),
        "enter": lambda: client.post(
            RESULTS, json=result_body(world.patient.email, world.hgb)
        ),
        "entered": lambda: client.get(ENTERED),
        "confirm": lambda: client.post(confirm_url(result_id)),
        "mine": lambda: client.get(MINE),
        "by_patient": lambda: client.get(patient_results_url(world.patient_id)),
    }
    return calls[key]()


@pytest.mark.parametrize("key", list(ALLOWED))
@pytest.mark.parametrize("role", ALL_ROLES)
def test_role_by_endpoint_matrix(
    client: TestClient, make_user: MakeUser, engine: Engine, role: str, key: str
) -> None:
    world = World(client, engine, make_user)
    result_id = world.enter()["id"]
    actor = (
        world.make_user(role, f"{role}-actor@test.example")
        if role not in {"patient", "lab_staff"}
        else None
    )
    if role == "patient":
        actor = world.make_user("patient", "second-patient@test.example")
    if role == "lab_staff":
        actor = world.make_user("lab_staff", "second-lab@test.example")
    assert actor is not None
    login(client, actor)
    response = call(client, key, world, result_id)
    if role in ALLOWED[key]:
        assert response.status_code not in (401, 403), (role, key, response.text)
    else:
        assert response.status_code == 403, (role, key, response.status_code)
        assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("key", list(ALLOWED))
def test_everything_requires_login(
    client: TestClient, make_user: MakeUser, engine: Engine, key: str
) -> None:
    world = World(client, engine, make_user)
    result_id = world.enter()["id"]
    client.cookies.clear()
    response = call(client, key, world, result_id)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"
