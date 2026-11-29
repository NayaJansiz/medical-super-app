import uuid

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from tests.care_helpers import (
    DOCTOR_PROFILE_URL,
    DOCTORS_URL,
    save_doctor_profile,
)
from tests.conftest import MakeUser
from tests.helpers import audit_rows, login


def test_doctor_creates_reads_and_updates_profile(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    doctor = make_user("doctor")
    login(client, doctor)
    assert client.get(DOCTOR_PROFILE_URL).status_code == 404  # none yet
    doctor_id = save_doctor_profile(client, "Cardiology")
    body = client.get(DOCTOR_PROFILE_URL).json()
    assert body == {
        "id": doctor_id,
        "full_name": "Test doctor",
        "specialty": "Cardiology",
    }
    updated = client.put(DOCTOR_PROFILE_URL, json={"specialty": "  Neurology  "})
    assert updated.json()["id"] == doctor_id
    assert updated.json()["specialty"] == "Neurology"  # trimmed
    assert [r.action for r in audit_rows(engine)] == [
        "doctor_profile.create",
        "doctor_profile.update",
    ]


def test_profile_validation(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("doctor"))
    for body in (
        {},
        {"specialty": ""},
        {"specialty": " "},
        {"specialty": "x"},
        {"specialty": "y" * 101},
        {"specialty": ["a"]},
    ):
        response = client.put(DOCTOR_PROFILE_URL, json=body)
        assert response.status_code == 400, body
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_patient_lists_only_doctors_with_a_profile(
    client: TestClient, make_user: MakeUser
) -> None:
    patient = make_user("patient")
    with_profile = make_user("doctor", email="a@test.example")
    make_user("doctor", email="b@test.example")  # a doctor without a profile
    login(client, with_profile)
    doctor_id = save_doctor_profile(client, "Cardiology")
    login(client, patient)
    listed = client.get(DOCTORS_URL).json()
    assert [d["id"] for d in listed] == [doctor_id]
    assert set(listed[0]) == {"id", "full_name", "specialty"}  # no email, no user id


def test_inactive_and_demoted_doctors_are_not_listed(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    from sqlalchemy.orm import Session

    from app.modules.auth.models import User
    from app.modules.care.models import DoctorProfile

    patient = make_user("patient")
    active = make_user("doctor", email="active@test.example")
    gone = make_user("doctor", email="gone@test.example")
    demoted = make_user("doctor", email="demoted@test.example")
    for user in (active, gone, demoted):
        login(client, user)
        save_doctor_profile(client)
    with Session(engine) as session:
        session.get(User, gone.id).is_active = False  # type: ignore[union-attr]
        session.get(User, demoted.id).role = "patient"  # type: ignore[union-attr]
        session.commit()
        active_profile = session.query(DoctorProfile).filter_by(user_id=active.id).one()
        active_id = str(active_profile.id)
    login(client, patient)
    assert [d["id"] for d in client.get(DOCTORS_URL).json()] == [active_id]


def test_demoted_doctor_loses_doctor_endpoints(
    client: TestClient, make_user: MakeUser
) -> None:
    doctor = make_user("doctor")
    admin = make_user("super_admin")
    login(client, doctor)
    save_doctor_profile(client)
    login(client, admin)
    changed = client.post(
        f"/api/v1/admin/users/{doctor.id}/role", json={"role": "patient"}
    )
    assert changed.status_code == 200
    login(client, doctor)  # same person, now a patient
    assert client.get(DOCTOR_PROFILE_URL).status_code == 403
    assert client.put(DOCTOR_PROFILE_URL, json={"specialty": "x2"}).status_code == 403
    assert client.get("/api/v1/doctors/me/slots").status_code == 403


def test_unknown_doctor_slots_are_404(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("patient"))
    assert client.get(f"{DOCTORS_URL}/{uuid.uuid4()}/slots").status_code == 404
