"""Dashboard: each role gets its own fields, counting only its own data."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.modules.auth.roles import ALL_ROLES
from app.modules.education.models import Course, QuizAttempt
from tests.billing_helpers import issue, make_appointment
from tests.conftest import MakeUser
from tests.helpers import expire_consent, grant, login
from tests.test_pharmacy import add_drug

URL = "/api/v1/dashboard"
FIELDS = {
    "patient": {
        "upcoming_appointments",
        "unpaid_invoices",
        "active_consents",
        "confirmed_lab_results",
    },
    "doctor": {
        "requested",
        "upcoming_confirmed",
        "unpaid_invoices_issued",
        "patients_with_consent",
    },
    "pharmacist": {"drugs", "unverified_drugs"},
    "lab_staff": {"awaiting_confirmation"},
    "student": {"attempts", "average_score"},
    "super_admin": {"users_by_role", "audit_rows_24h"},
    "clinic_admin": set(),
}


def test_requires_login(client: TestClient) -> None:
    assert client.get(URL).status_code == 401


@pytest.mark.parametrize("role", ALL_ROLES)
def test_each_role_gets_only_its_fields(
    client: TestClient, make_user: MakeUser, role: str
) -> None:
    login(client, make_user(role))
    response = client.get(URL)
    assert response.status_code == 200, response.text
    assert set(response.json()) == FIELDS[role]


def test_patient_and_doctor_counts_are_their_own(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    doctor, patient, done = make_appointment(client, make_user)
    assert issue(client, done).status_code == 201
    make_appointment(client, make_user, "confirmed", doctor, patient, 48)
    make_appointment(client, make_user, "requested", doctor, patient, 72)
    make_appointment(client, make_user, "cancelled", doctor, patient, 96)
    login(client, patient)
    grant(client, doctor)
    expired = grant(client, doctor, scope="records:write")
    expire_consent(engine, expired)

    mine = client.get(URL).json()
    # The completed appointment's slot is still in the future but not upcoming.
    assert mine == {
        "upcoming_appointments": 2,
        "unpaid_invoices": 1,
        "active_consents": 1,
        "confirmed_lab_results": 0,
    }
    login(client, doctor)
    assert client.get(URL).json() == {
        "requested": 1,
        "upcoming_confirmed": 1,
        "unpaid_invoices_issued": 1,
        "patients_with_consent": 1,
    }
    for role in ("patient", "doctor"):
        login(client, make_user(role, email=f"other-{role}@test.example"))
        assert set(client.get(URL).json().values()) == {0}


def test_pharmacist_and_admin_counts(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    add_drug(engine, "Alphamed", "alpharin")
    login(client, make_user("pharmacist"))
    assert client.get(URL).json() == {"drugs": 1, "unverified_drugs": 1}
    login(client, make_user("super_admin"))
    body = client.get(URL).json()
    assert body["users_by_role"]["pharmacist"] == 1
    assert body["users_by_role"]["student"] == 0
    assert body["audit_rows_24h"] >= 0


def test_student_average_is_a_percentage_of_submitted_attempts(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    student = make_user("student")
    other = make_user("student", email="other@test.example")
    login(client, student)
    assert client.get(URL).json() == {"attempts": 0, "average_score": None}
    with Session(engine) as session:
        course = Course(title="Invented course", description="x")
        session.add(course)
        session.flush()
        for user, total, score in (
            (student, 4, 1),
            (student, 2, 2),
            (student, 5, None),  # not submitted: counted, not averaged
            (other, 1, 0),
        ):
            session.add(
                QuizAttempt(
                    user_id=user.id,
                    course_id=course.id,
                    question_ids=["q"] * total,
                    started_at=utcnow(),
                    score=score,
                )
            )
        session.commit()
    assert client.get(URL).json() == {"attempts": 3, "average_score": 62.5}
