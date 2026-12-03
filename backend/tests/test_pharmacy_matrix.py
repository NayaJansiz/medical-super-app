"""Authorization matrix for the pharmacy endpoints: every role, every endpoint."""

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine

from app.modules.auth.roles import ALL_ROLES
from tests.conftest import MakeUser
from tests.helpers import login
from tests.test_pharmacy import CHECK, DRUGS, add_drug

ALLOWED = {"patient", "doctor", "pharmacist", "super_admin"}
ENDPOINTS = ["search", "detail", "alternatives", "check"]


def call(client: TestClient, key: str, first: str, second: str) -> Response:
    calls: dict[str, Callable[[], Response]] = {
        "search": lambda: client.get(DRUGS, params={"q": "alpha"}),
        "detail": lambda: client.get(f"{DRUGS}/{first}"),
        "alternatives": lambda: client.get(f"{DRUGS}/{first}/alternatives"),
        "check": lambda: client.post(CHECK, json={"drug_ids": [first, second]}),
    }
    return calls[key]()


@pytest.mark.parametrize("key", ENDPOINTS)
@pytest.mark.parametrize("role", ALL_ROLES)
def test_role_by_endpoint_matrix(
    client: TestClient, make_user: MakeUser, engine: Engine, role: str, key: str
) -> None:
    first = add_drug(engine, "Alphamed", "alpharin")
    second = add_drug(engine, "Betazol", "betazol")
    login(client, make_user(role))
    response = call(client, key, first, second)
    if role in ALLOWED:
        assert response.status_code == 200, (role, key, response.text)
    else:
        assert response.status_code == 403, (role, key, response.status_code)
        assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("key", ENDPOINTS)
def test_everything_requires_login(client: TestClient, key: str) -> None:
    response = call(client, key, str(uuid.uuid4()), str(uuid.uuid4()))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"
