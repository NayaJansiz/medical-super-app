import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.scripts.seed import seed_lab
from tests.conftest import MakeUser
from tests.helpers import create_profile, login

TESTS = "/api/v1/lab/tests"
RESULTS = "/api/v1/lab/results"
ENTERED = "/api/v1/lab/results/entered"
MINE = "/api/v1/patients/me/lab-results"


def patient_results_url(patient_id: str | uuid.UUID) -> str:
    return f"/api/v1/patients/{patient_id}/lab-results"


def confirm_url(result_id: str) -> str:
    return f"{RESULTS}/{result_id}/confirm"


def hours_ago(hours: float = 2) -> str:
    return (datetime.now(UTC) - timedelta(hours=hours)).isoformat()


def test_id_for(client: TestClient, code: str) -> str:
    response = client.get(TESTS)
    assert response.status_code == 200, response.text
    return next(str(t["id"]) for t in response.json() if t["code"] == code)


def result_body(
    email: str,
    test_id: str,
    value: float = 14.0,
    sex: str = "male",
    age: int = 30,
) -> dict[str, Any]:
    return {
        "patient_email": email,
        "test_id": test_id,
        "value": value,
        "sex": sex,
        "age_years": age,
        "taken_at": hours_ago(),
    }


class World:
    """A seeded catalogue, one patient with a profile, one lab staff user."""

    def __init__(self, client: TestClient, engine: Engine, make_user: MakeUser) -> None:
        with Session(engine) as session:
            seed_lab(session)
        self.client = client
        self.make_user = make_user
        self.patient: User = make_user("patient", "patient@test.example")
        self.lab: User = make_user("lab_staff", "lab@test.example")
        login(client, self.patient)
        self.patient_id = create_profile(client)
        login(client, self.lab)
        self.hgb = test_id_for(client, "HGB")
        self.glu = test_id_for(client, "GLU")

    def enter(self, **changes: Any) -> dict[str, Any]:
        """As lab staff. Returns the created result."""
        login(self.client, self.lab)
        body = result_body(self.patient.email, self.hgb) | changes
        response = self.client.post(RESULTS, json=body)
        assert response.status_code == 201, response.text
        return dict(response.json())

    def confirm(self, result_id: str) -> dict[str, Any]:
        login(self.client, self.lab)
        response = self.client.post(confirm_url(result_id))
        assert response.status_code == 200, response.text
        return dict(response.json())
