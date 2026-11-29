import uuid
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.care.models import Appointment, AvailabilitySlot
from tests.care_helpers import (
    APPOINTMENTS_URL,
    MY_SLOTS_URL,
    add_slot,
    at,
    book_slot,
    save_doctor_profile,
    slots_url,
)
from tests.conftest import MakeUser
from tests.helpers import MY_AUDIT_URL, audit_rows, create_profile, login


@dataclass
class Setup:
    doctor: User
    patient: User
    doctor_id: str
    slot_id: str


def setup(client: TestClient, make_user: MakeUser, slot_hours: float = 24) -> Setup:
    """A doctor with a profile and one slot, and a patient with a profile.
    Leaves the patient logged in."""
    doctor = make_user("doctor", email="doctor@test.example")
    patient = make_user("patient", email="patient@test.example")
    login(client, doctor)
    doctor_id = save_doctor_profile(client)
    slot_id = add_slot(client, slot_hours)
    login(client, patient)
    create_profile(client)
    return Setup(doctor, patient, doctor_id, slot_id)


def second_patient(
    client: TestClient, make_user: MakeUser, name: str = "second"
) -> User:
    user = make_user("patient", email=f"{name}@test.example")
    login(client, user)
    create_profile(client)
    return user


def set_status(engine: Engine, appointment_id: str, status: str) -> None:
    with Session(engine) as session:
        row = session.get(Appointment, uuid.UUID(appointment_id))
        assert row is not None
        row.status = status
        session.commit()


def start_slot_in_the_past(engine: Engine, slot_id: str) -> None:
    with Session(engine) as session:
        row = session.get(AvailabilitySlot, uuid.UUID(slot_id))
        assert row is not None
        row.starts_at, row.ends_at = at(-2), at(-1)
        session.commit()


# --- the happy path -------------------------------------------------------


def test_full_lifecycle_request_confirm_complete(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    booked = client.post(APPOINTMENTS_URL, json={"slot_id": s.slot_id})
    assert booked.status_code == 201
    body = booked.json()
    appointment_id = body["id"]
    assert body["status"] == "requested"
    assert body["jitsi_url"] is None
    assert body["doctor_id"] == s.doctor_id
    assert body["doctor_name"] == "Test doctor"
    assert body["specialty"] == "Cardiology"
    assert body["slot_id"] == s.slot_id
    assert "patient_id" not in body  # never hands out the patient's record id

    login(client, s.doctor)
    confirmed = client.post(f"{APPOINTMENTS_URL}/{appointment_id}/confirm")
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["jitsi_url"].startswith("https://meet.jit.si/msa-")
    assert confirmed.json()["patient_name"] == "Test patient"

    done = client.post(f"{APPOINTMENTS_URL}/{appointment_id}/complete")
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    assert done.json()["jitsi_url"] is not None

    login(client, s.patient)
    seen = client.get(f"{APPOINTMENTS_URL}/{appointment_id}").json()
    assert seen["status"] == "completed"
    assert seen["jitsi_url"] == done.json()["jitsi_url"]


def test_each_confirmation_gets_its_own_unguessable_room(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    login(client, s.doctor)
    second_slot = add_slot(client, 48)
    login(client, s.patient)
    first = book_slot(client, s.slot_id)
    second = book_slot(client, second_slot)
    login(client, s.doctor)
    urls = [
        client.post(f"{APPOINTMENTS_URL}/{a}/confirm").json()["jitsi_url"]
        for a in (first, second)
    ]
    assert urls[0] != urls[1]
    for url, appointment_id in zip(urls, (first, second), strict=True):
        assert appointment_id not in url
        assert s.doctor_id not in url and s.slot_id not in url
        assert len(url.rsplit("/", 1)[1]) >= 20


def test_jitsi_base_url_comes_from_the_environment(
    client: TestClient, make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JITSI_BASE_URL", "https://video.example.org/")
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    login(client, s.doctor)
    url = client.post(f"{APPOINTMENTS_URL}/{appointment_id}/confirm").json()[
        "jitsi_url"
    ]
    assert url.startswith("https://video.example.org/msa-")


def test_link_is_hidden_unless_confirmed_or_completed(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    login(client, s.doctor)
    client.post(f"{APPOINTMENTS_URL}/{appointment_id}/confirm")
    login(client, s.patient)
    assert client.get(f"{APPOINTMENTS_URL}/{appointment_id}").json()["jitsi_url"]
    client.post(f"{APPOINTMENTS_URL}/{appointment_id}/cancel")
    assert (
        client.get(f"{APPOINTMENTS_URL}/{appointment_id}").json()["jitsi_url"] is None
    )


# --- booking rules --------------------------------------------------------


def test_booking_requires_a_patient_profile(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    newcomer = make_user("patient", email="new@test.example")
    login(client, newcomer)
    response = client.post(APPOINTMENTS_URL, json={"slot_id": s.slot_id})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PROFILE_REQUIRED"


def test_booking_validation_and_unknown_slot(
    client: TestClient, make_user: MakeUser
) -> None:
    setup(client, make_user)
    for body in ({}, {"slot_id": "nope"}, {"slot_id": None}):
        response = client.post(APPOINTMENTS_URL, json=body)
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert (
        client.post(APPOINTMENTS_URL, json={"slot_id": str(uuid.uuid4())}).status_code
        == 404
    )


def test_cannot_book_a_slot_that_already_started(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    s = setup(client, make_user)
    start_slot_in_the_past(engine, s.slot_id)
    response = client.post(APPOINTMENTS_URL, json={"slot_id": s.slot_id})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SLOT_UNAVAILABLE"


def test_second_booking_of_the_same_slot_fails(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    book_slot(client, s.slot_id)
    again = client.post(APPOINTMENTS_URL, json={"slot_id": s.slot_id})  # same patient
    assert again.status_code == 409
    other = second_patient(client, make_user)
    assert other.id != s.patient.id
    rival = client.post(APPOINTMENTS_URL, json={"slot_id": s.slot_id})
    assert rival.status_code == 409
    assert rival.json()["error"]["code"] == "SLOT_UNAVAILABLE"


def test_cancelling_frees_the_slot_for_someone_else(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    first = book_slot(client, s.slot_id)
    assert client.post(f"{APPOINTMENTS_URL}/{first}/cancel").status_code == 200
    second_patient(client, make_user)
    book_slot(client, s.slot_id)  # works now


def test_a_completed_appointment_keeps_its_slot(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    set_status(engine, appointment_id, "completed")
    second_patient(client, make_user)
    assert client.post(APPOINTMENTS_URL, json={"slot_id": s.slot_id}).status_code == 409


def test_booked_slots_disappear_from_the_patient_view_and_return_on_cancel(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    assert [x["id"] for x in client.get(slots_url(s.doctor_id)).json()] == [s.slot_id]
    appointment_id = book_slot(client, s.slot_id)
    assert client.get(slots_url(s.doctor_id)).json() == []
    client.post(f"{APPOINTMENTS_URL}/{appointment_id}/cancel")
    assert [x["id"] for x in client.get(slots_url(s.doctor_id)).json()] == [s.slot_id]


def test_doctor_sees_booked_flag_and_cannot_delete_a_slot_with_appointments(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    login(client, s.doctor)
    mine = client.get(MY_SLOTS_URL).json()
    assert [(x["id"], x["is_booked"]) for x in mine] == [(s.slot_id, True)]
    blocked = client.delete(f"{MY_SLOTS_URL}/{s.slot_id}")
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "SLOT_HAS_APPOINTMENTS"
    # History is kept even after a cancellation.
    client.post(f"{APPOINTMENTS_URL}/{appointment_id}/cancel")
    assert client.delete(f"{MY_SLOTS_URL}/{s.slot_id}").status_code == 409


def test_a_demoted_doctors_slots_cannot_be_booked(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    admin = make_user("super_admin")
    login(client, admin)
    client.post(f"/api/v1/admin/users/{s.doctor.id}/role", json={"role": "student"})
    login(client, s.patient)
    assert client.post(APPOINTMENTS_URL, json={"slot_id": s.slot_id}).status_code == 404


# --- the state machine ----------------------------------------------------

# (action, starting status, expected HTTP status, expected new status)
TRANSITION_CASES = [
    ("confirm", "requested", 200, "confirmed"),
    ("confirm", "confirmed", 409, None),
    ("confirm", "completed", 409, None),
    ("confirm", "cancelled", 409, None),
    ("complete", "requested", 409, None),
    ("complete", "confirmed", 200, "completed"),
    ("complete", "completed", 409, None),
    ("complete", "cancelled", 409, None),
    ("cancel", "requested", 200, "cancelled"),
    ("cancel", "confirmed", 200, "cancelled"),
    ("cancel", "completed", 409, None),
    ("cancel", "cancelled", 409, None),
]


@pytest.mark.parametrize(("action", "start", "http", "end"), TRANSITION_CASES)
def test_transition_table_for_the_doctor(
    client: TestClient,
    make_user: MakeUser,
    engine: Engine,
    action: str,
    start: str,
    http: int,
    end: str | None,
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    set_status(engine, appointment_id, start)
    login(client, s.doctor)
    response = client.post(f"{APPOINTMENTS_URL}/{appointment_id}/{action}")
    assert response.status_code == http, response.text
    if end is not None:
        assert response.json()["status"] == end
    else:
        assert response.json()["error"]["code"] == "INVALID_TRANSITION"
        login(client, s.patient)
        assert (
            client.get(f"{APPOINTMENTS_URL}/{appointment_id}").json()["status"] == start
        )


@pytest.mark.parametrize(
    ("start", "http"),
    [("requested", 200), ("confirmed", 200), ("completed", 409), ("cancelled", 409)],
)
def test_patient_cancel_follows_the_same_table(
    client: TestClient, make_user: MakeUser, engine: Engine, start: str, http: int
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    set_status(engine, appointment_id, start)
    assert (
        client.post(f"{APPOINTMENTS_URL}/{appointment_id}/cancel").status_code == http
    )


def test_patient_cannot_confirm_or_complete(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    for action in ("confirm", "complete"):
        response = client.post(f"{APPOINTMENTS_URL}/{appointment_id}/{action}")
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("action", ["confirm", "cancel"])
def test_cannot_confirm_or_cancel_after_the_slot_started(
    client: TestClient, make_user: MakeUser, engine: Engine, action: str
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    if action == "cancel":
        set_status(engine, appointment_id, "confirmed")
    start_slot_in_the_past(engine, s.slot_id)
    login(client, s.doctor)
    response = client.post(f"{APPOINTMENTS_URL}/{appointment_id}/{action}")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SLOT_STARTED"


def test_doctor_can_complete_after_the_slot_started(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    set_status(engine, appointment_id, "confirmed")
    start_slot_in_the_past(engine, s.slot_id)
    login(client, s.doctor)
    assert (
        client.post(f"{APPOINTMENTS_URL}/{appointment_id}/complete").status_code == 200
    )


# --- who sees what --------------------------------------------------------


def test_each_side_lists_only_their_own_appointments(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    mine = book_slot(client, s.slot_id)
    login(client, s.doctor)
    other_slot = add_slot(client, 48)
    stranger = second_patient(client, make_user, "stranger")
    theirs = book_slot(client, other_slot)
    assert stranger.id != s.patient.id
    login(client, s.patient)
    assert [a["id"] for a in client.get(APPOINTMENTS_URL).json()] == [mine]
    login(client, stranger)
    assert [a["id"] for a in client.get(APPOINTMENTS_URL).json()] == [theirs]
    login(client, s.doctor)
    assert {a["id"] for a in client.get(APPOINTMENTS_URL).json()} == {mine, theirs}
    other_doctor = make_user("doctor", email="elsewhere@test.example")
    login(client, other_doctor)
    save_doctor_profile(client, "Dermatology")
    assert client.get(APPOINTMENTS_URL).json() == []


def test_list_filter_and_paging(client: TestClient, make_user: MakeUser) -> None:
    s = setup(client, make_user)
    first = book_slot(client, s.slot_id)
    login(client, s.doctor)
    second_slot = add_slot(client, 48)
    login(client, s.patient)
    second = book_slot(client, second_slot)
    client.post(f"{APPOINTMENTS_URL}/{second}/cancel")
    got = client.get(APPOINTMENTS_URL, params={"status": "cancelled"}).json()
    assert [a["id"] for a in got] == [second]
    ordered = client.get(APPOINTMENTS_URL).json()
    assert [a["id"] for a in ordered] == [first, second]  # soonest first
    assert len(client.get(APPOINTMENTS_URL, params={"limit": 1}).json()) == 1
    for params in ({"status": "bogus"}, {"limit": 0}, {"limit": 201}, {"offset": -1}):
        assert client.get(APPOINTMENTS_URL, params=params).status_code == 400


def test_patient_without_a_profile_sees_an_empty_list(
    client: TestClient, make_user: MakeUser
) -> None:
    login(client, make_user("patient"))
    assert client.get(APPOINTMENTS_URL).json() == []


# --- IDOR -----------------------------------------------------------------


def test_another_patient_cannot_read_or_cancel(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    second_patient(client, make_user, "mallory")
    url = f"{APPOINTMENTS_URL}/{appointment_id}"
    assert client.get(url).status_code == 404
    assert client.post(f"{url}/cancel").status_code == 404
    login(client, s.patient)
    assert client.get(url).json()["status"] == "requested"  # untouched


def test_another_doctor_cannot_read_confirm_or_cancel(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    rival = make_user("doctor", email="rival@test.example")
    login(client, rival)
    save_doctor_profile(client, "Surgery")
    url = f"{APPOINTMENTS_URL}/{appointment_id}"
    assert client.get(url).status_code == 404
    for action in ("confirm", "complete", "cancel"):
        assert client.post(f"{url}/{action}").status_code == 404
    login(client, s.patient)
    assert client.get(url).json()["status"] == "requested"


def test_unknown_appointment_looks_the_same_as_someone_elses(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    second_patient(client, make_user, "mallory")
    foreign = client.get(f"{APPOINTMENTS_URL}/{appointment_id}")
    unknown = client.get(f"{APPOINTMENTS_URL}/{uuid.uuid4()}")
    assert foreign.status_code == unknown.status_code == 404
    assert foreign.json() == unknown.json()


def test_a_demoted_doctor_cannot_act_on_old_appointments(
    client: TestClient, make_user: MakeUser
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    admin = make_user("super_admin")
    login(client, admin)
    client.post(f"/api/v1/admin/users/{s.doctor.id}/role", json={"role": "patient"})
    login(client, s.doctor)  # now a patient
    url = f"{APPOINTMENTS_URL}/{appointment_id}"
    assert client.post(f"{url}/confirm").status_code == 403
    assert client.get(url).status_code == 404  # not a party as a patient
    assert client.get(APPOINTMENTS_URL).json() == []


# --- audit ----------------------------------------------------------------


def test_every_step_is_audited(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    client.get(f"{APPOINTMENTS_URL}/{appointment_id}")
    client.get(APPOINTMENTS_URL)
    login(client, s.doctor)
    client.post(f"{APPOINTMENTS_URL}/{appointment_id}/confirm")
    client.post(f"{APPOINTMENTS_URL}/{appointment_id}/complete")
    rows = [r for r in audit_rows(engine) if r.resource_type == "appointment"]
    assert [(r.action, r.outcome) for r in rows] == [
        ("appointment.request", "success"),
        ("appointment.read", "success"),
        ("appointment.list", "success"),
        ("appointment.confirm", "success"),
        ("appointment.complete", "success"),
    ]
    assert rows[0].actor_id == s.patient.id
    assert rows[3].actor_id == s.doctor.id
    assert rows[3].detail == "requested->confirmed"
    assert rows[4].detail == "confirmed->completed"
    assert rows[2].detail == "count=1"
    assert all(str(r.resource_id) == appointment_id for r in rows if r.resource_id)


def test_cancel_is_audited_with_who_did_it(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    client.post(f"{APPOINTMENTS_URL}/{appointment_id}/cancel")
    row = [r for r in audit_rows(engine) if r.action == "appointment.cancel"][0]
    assert row.actor_id == s.patient.id
    assert row.detail == "requested->cancelled"


def test_denied_attempts_are_audited_and_visible_to_the_patient(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    mallory = second_patient(client, make_user, "mallory")
    client.get(f"{APPOINTMENTS_URL}/{appointment_id}")
    client.post(f"{APPOINTMENTS_URL}/{appointment_id}/cancel")
    denied = [r for r in audit_rows(engine) if r.outcome == "denied"]
    assert [r.action for r in denied] == ["appointment.read", "appointment.cancel"]
    assert all(r.actor_id == mallory.id for r in denied)
    login(client, s.patient)
    entries = client.get(MY_AUDIT_URL, params={"others_only": "true"}).json()
    assert {(e["actor_id"], e["outcome"]) for e in entries} == {
        (str(mallory.id), "denied")
    }


def test_audit_rows_never_contain_the_video_link(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    s = setup(client, make_user)
    appointment_id = book_slot(client, s.slot_id)
    login(client, s.doctor)
    url = client.post(f"{APPOINTMENTS_URL}/{appointment_id}/confirm").json()[
        "jitsi_url"
    ]
    room = url.rsplit("/", 1)[1]
    for row in audit_rows(engine):
        assert room not in f"{row.action}{row.detail}{row.resource_type}"
