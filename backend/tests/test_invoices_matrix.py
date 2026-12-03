"""Authorization matrix for billing: every role against every endpoint.

Each case builds a doctor, a patient, a completed appointment and an invoice,
then calls the endpoint as a *different* user of the given role.
403 means the role may not use the endpoint. 404 means the role may try,
but the record is not theirs. 200/201 means allowed.
"""

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from app.modules.auth.roles import ALL_ROLES
from tests.billing_helpers import INVOICES_URL, PAYMENTS_URL, issue, make_appointment
from tests.conftest import MakeUser
from tests.helpers import login

# endpoint key -> status per role. A role that is not listed gets 403.
EXPECTED: dict[str, dict[str, int]] = {
    "create": {"doctor": 404},  # a doctor, but not this appointment's doctor
    "list": {"patient": 200, "doctor": 200},
    "get": {"patient": 404, "doctor": 404},  # allowed to try, not their invoice
    "pay": {"doctor": 404},
    "payments": {"doctor": 200},
}


def call(client: TestClient, key: str, invoice_id: str, appt: str) -> Response:
    calls: dict[str, Callable[[], Response]] = {
        "create": lambda: client.post(
            INVOICES_URL, json={"appointment_id": appt, "amount": 100}
        ),
        "list": lambda: client.get(INVOICES_URL),
        "get": lambda: client.get(f"{INVOICES_URL}/{invoice_id}"),
        "pay": lambda: client.post(f"{INVOICES_URL}/{invoice_id}/pay"),
        "payments": lambda: client.get(PAYMENTS_URL),
    }
    return calls[key]()


CASES = [(key, role) for key in EXPECTED for role in ALL_ROLES]


@pytest.mark.parametrize(("key", "role"), CASES)
def test_role_against_endpoint(
    client: TestClient, make_user: MakeUser, key: str, role: str
) -> None:
    _, _, appt = make_appointment(client, make_user)
    invoice_id = issue(client, appt).json()["id"]
    actor = make_user(role, email=f"actor-{role}@test.example")
    login(client, actor)
    expected = EXPECTED[key].get(role, 403)
    response = call(client, key, invoice_id, appt)
    assert response.status_code == expected, f"{key} as {role}: {response.text}"
    if expected == 403:
        assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("key", list(EXPECTED))
def test_every_endpoint_requires_login(
    client: TestClient, make_user: MakeUser, key: str
) -> None:
    _, _, appt = make_appointment(client, make_user)
    invoice_id = issue(client, appt).json()["id"]
    client.post("/api/v1/auth/logout")
    response = call(client, key, invoice_id or str(uuid.uuid4()), appt)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"
