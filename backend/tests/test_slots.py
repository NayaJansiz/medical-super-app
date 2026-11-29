import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from tests.care_helpers import (
    MY_SLOTS_URL,
    add_slot,
    at,
    save_doctor_profile,
    slot_body,
    slots_url,
)
from tests.conftest import MakeUser
from tests.helpers import audit_rows, login


def test_doctor_creates_lists_and_deletes_a_slot(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    login(client, make_user("doctor"))
    doctor_id = save_doctor_profile(client)
    created = client.post(MY_SLOTS_URL, json=slot_body(24, 30))
    assert created.status_code == 201
    slot = created.json()
    assert slot["doctor_id"] == doctor_id
    assert [s["id"] for s in client.get(MY_SLOTS_URL).json()] == [slot["id"]]
    assert client.delete(f"{MY_SLOTS_URL}/{slot['id']}").status_code == 204
    assert client.get(MY_SLOTS_URL).json() == []
    actions = [r.action for r in audit_rows(engine)]
    assert actions == ["doctor_profile.create", "slot.create", "slot.delete"]


def test_slot_needs_a_doctor_profile(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("doctor"))
    response = client.post(MY_SLOTS_URL, json=slot_body())
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PROFILE_REQUIRED"
    assert client.get(MY_SLOTS_URL).json() == []


def _bad_bodies() -> list[dict[str, str]]:
    start = at(24)
    return [
        {"starts_at": start.isoformat()},  # no end
        {"starts_at": at(24).isoformat(), "ends_at": at(23).isoformat()},  # ends before
        {"starts_at": at(24).isoformat(), "ends_at": at(24).isoformat()},  # empty
        slot_body(24, 14),  # too short
        slot_body(24, 121),  # too long
        slot_body(-2, 30),  # in the past
        slot_body(24 * 91, 30),  # too far ahead
        {"starts_at": "2030-01-01T10:00:00", "ends_at": "2030-01-01T10:30:00"},  # no tz
        {"starts_at": "not a date", "ends_at": "nope"},
    ]


@pytest.mark.parametrize("body", _bad_bodies())
def test_slot_validation(
    client: TestClient, make_user: MakeUser, body: dict[str, str]
) -> None:
    login(client, make_user("doctor"))
    save_doctor_profile(client)
    response = client.post(MY_SLOTS_URL, json=body)
    assert response.status_code == 400, body
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("start_hours", "minutes", "expected"),
    [
        (24, 30, 409),  # same window
        (24.25, 30, 409),  # starts inside
        (23.75, 30, 409),  # ends inside
        (23, 180 - 60, 409),  # contains the first slot (23h to 25h)
        (24.5, 30, 201),  # starts exactly when the first ends
        (23.5, 30, 201),  # ends exactly when the first starts
    ],
)
def test_slot_overlap_rules(
    client: TestClient,
    make_user: MakeUser,
    start_hours: float,
    minutes: int,
    expected: int,
) -> None:
    login(client, make_user("doctor"))
    save_doctor_profile(client)
    add_slot(client, 24, 30)
    response = client.post(MY_SLOTS_URL, json=slot_body(start_hours, minutes))
    assert response.status_code == expected, response.text
    if expected == 409:
        assert response.json()["error"]["code"] == "SLOT_OVERLAP"


def test_two_doctors_may_offer_the_same_time(
    client: TestClient, make_user: MakeUser
) -> None:
    for email in ("a@test.example", "b@test.example"):
        login(client, make_user("doctor", email=email))
        save_doctor_profile(client)
        add_slot(client, 24, 30)


def test_doctor_cannot_delete_another_doctors_slot(
    client: TestClient, make_user: MakeUser
) -> None:
    owner = make_user("doctor", email="owner@test.example")
    other = make_user("doctor", email="other@test.example")
    login(client, owner)
    save_doctor_profile(client)
    slot_id = add_slot(client)
    login(client, other)
    save_doctor_profile(client)
    assert client.delete(f"{MY_SLOTS_URL}/{slot_id}").status_code == 404
    assert client.delete(f"{MY_SLOTS_URL}/{uuid.uuid4()}").status_code == 404
    login(client, owner)
    assert [s["id"] for s in client.get(MY_SLOTS_URL).json()] == [slot_id]


def test_doctor_sees_only_their_own_slots(
    client: TestClient, make_user: MakeUser
) -> None:
    first = make_user("doctor", email="first@test.example")
    second = make_user("doctor", email="second@test.example")
    login(client, first)
    save_doctor_profile(client)
    add_slot(client, 24)
    login(client, second)
    save_doctor_profile(client)
    assert client.get(MY_SLOTS_URL).json() == []


def test_include_past_shows_older_slots(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    from sqlalchemy.orm import Session

    from app.modules.care.models import AvailabilitySlot

    login(client, make_user("doctor"))
    save_doctor_profile(client)
    slot_id = add_slot(client, 24)
    with Session(engine) as session:
        row = session.get(AvailabilitySlot, uuid.UUID(slot_id))
        assert row is not None
        row.starts_at = at(-5)
        row.ends_at = at(-4)
        session.commit()
    assert client.get(MY_SLOTS_URL).json() == []
    past = client.get(MY_SLOTS_URL, params={"include_past": "true"}).json()
    assert [s["id"] for s in past] == [slot_id]


def test_patient_sees_future_slots_of_a_bookable_doctor(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    from sqlalchemy.orm import Session

    from app.modules.care.models import AvailabilitySlot

    patient = make_user("patient")
    doctor = make_user("doctor")
    login(client, doctor)
    doctor_id = save_doctor_profile(client)
    later = add_slot(client, 48)
    sooner = add_slot(client, 24)
    expired = add_slot(client, 72)
    with Session(engine) as session:
        row = session.get(AvailabilitySlot, uuid.UUID(expired))
        assert row is not None
        row.starts_at, row.ends_at = at(-3), at(-2)
        session.commit()
    login(client, patient)
    slots = client.get(slots_url(doctor_id)).json()
    assert [s["id"] for s in slots] == [sooner, later]  # soonest first, no past


def test_demoted_doctor_slots_are_no_longer_offered(
    client: TestClient, make_user: MakeUser
) -> None:
    patient = make_user("patient")
    doctor = make_user("doctor")
    admin = make_user("super_admin")
    login(client, doctor)
    doctor_id = save_doctor_profile(client)
    add_slot(client)
    login(client, admin)
    client.post(f"/api/v1/admin/users/{doctor.id}/role", json={"role": "student"})
    login(client, patient)
    assert client.get(slots_url(doctor_id)).status_code == 404
