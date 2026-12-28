"""Sharing the health card by code: who can make one and what it opens."""

import uuid
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.core.timeutil import utcnow
from app.modules.auth.models import User
from app.modules.auth.roles import ALL_ROLES
from app.modules.cards import service
from app.modules.cards.models import CardShare
from app.modules.care.models import Appointment, AvailabilitySlot
from app.modules.records.models import PatientProfile
from tests.care_helpers import add_slot, book_slot, save_doctor_profile
from tests.conftest import MakeUser
from tests.helpers import MY_AUDIT_URL, audit_rows, create_profile, login

URL = "/api/v1/card-shares"
OPEN_URL = f"{URL}/open"


def make_code(client: TestClient, **body: int) -> dict[str, Any]:
    response = client.post(URL, json=body)
    assert response.status_code == 201, response.text
    return dict(response.json())


def open_code(client: TestClient, token: str) -> Any:
    """As a stranger: whoever is signed in must make no difference."""
    client.cookies.clear()
    return client.post(OPEN_URL, json={"token": token})


@pytest.fixture
def patient(client: TestClient, make_user: MakeUser) -> User:
    user = make_user("patient")
    login(client, user)
    create_profile(client, "Penicillin")
    return user


def change(engine: Engine, share_id: str, **values: Any) -> None:
    with Session(engine) as session:
        share = session.get_one(CardShare, uuid.UUID(share_id))
        for name, value in values.items():
            setattr(share, name, value)
        session.commit()


def test_a_stranger_with_the_code_sees_the_card_and_nothing_else(
    client: TestClient, patient: User
) -> None:
    code = make_code(client)
    response = open_code(client, code["token"])
    assert response.status_code == 200
    card = response.json()
    assert set(card) == {
        "full_name",
        "allergies",
        "medical_history",
        "medication_history",
        "surgeries",
        "updated_at",
        "visits",
        "expires_at",
    }
    assert (card["full_name"], card["allergies"]) == ("Test patient", "Penicillin")
    assert (card["surgeries"], card["visits"]) == (None, [])
    assert patient.email not in response.text
    assert str(patient.id) not in response.text
    assert response.headers["Cache-Control"] == "no-store"
    # The code is not a login.
    assert "set-cookie" not in response.headers
    assert client.get("/api/v1/patients/me/profile").status_code == 401


def test_only_the_latest_five_completed_visits_are_on_it(
    client: TestClient, make_user: MakeUser, patient: User, engine: Engine
) -> None:
    doctor = make_user("doctor")
    login(client, doctor)
    save_doctor_profile(client)
    slots = [add_slot(client, start_hours=24 + n) for n in range(7)]
    login(client, patient)
    for slot in slots:
        book_slot(client, slot)
    with Session(engine) as session:
        rows = session.execute(
            select(Appointment, AvailabilitySlot.starts_at)
            .join(AvailabilitySlot)
            .order_by(AvailabilitySlot.starts_at)
        ).all()
        # All but the last happened.
        for appointment, _ in rows[:-1]:
            appointment.status = "completed"
            appointment.jitsi_url = "https://video.example/secret-room"
        happened = [starts_at for _, starts_at in rows[:-1]]
        session.commit()
    response = open_code(client, make_code(client)["token"])
    visits = response.json()["visits"]
    assert [v["starts_at"][:16] for v in visits] == [
        time.isoformat()[:16] for time in reversed(happened[1:])
    ]
    assert set(visits[0]) == {"starts_at", "doctor_name", "specialty"}
    assert "secret-room" not in response.text


def test_the_code_is_stored_only_as_a_hash_and_shown_once(
    client: TestClient, patient: User, engine: Engine
) -> None:
    code = make_code(client)
    assert len(code["token"]) >= 43
    with Session(engine) as session:
        share = session.scalars(select(CardShare)).one()
        assert share.token_hash == hash_token(code["token"])
        assert share.is_synthetic is True
    listed = client.get(URL)
    assert [entry["id"] for entry in listed.json()] == [code["id"]]
    assert code["token"] not in listed.text
    assert make_code(client)["token"] != code["token"]


@pytest.mark.parametrize(("body", "hours"), [({}, 24), ({"hours": 1}, 1)])
def test_it_ends_after_a_day_unless_another_time_is_chosen(
    client: TestClient, patient: User, engine: Engine, body: dict[str, int], hours: int
) -> None:
    make_code(client, **body)
    with Session(engine) as session:
        share = session.scalars(select(CardShare)).one()
        assert share.expires_at - share.created_at == pytest.approx(
            timedelta(hours=hours), abs=timedelta(seconds=5)
        )


@pytest.mark.parametrize("hours", [0, -1, 2, 1000, "forever", None])
def test_no_other_length_is_accepted(
    client: TestClient, patient: User, hours: Any
) -> None:
    assert client.post(URL, json={"hours": hours}).status_code == 400


def test_wrong_ended_and_cancelled_codes_all_look_the_same(
    client: TestClient, patient: User, engine: Engine
) -> None:
    ended, cancelled = make_code(client), make_code(client)
    change(engine, ended["id"], expires_at=utcnow() - timedelta(seconds=1))
    assert client.post(f"{URL}/{cancelled['id']}/revoke").status_code == 204
    assert client.post(f"{URL}/{cancelled['id']}/revoke").status_code == 204
    assert client.get(URL).json() == []
    answers = [
        open_code(client, token)
        for token in ("not-a-code", ended["token"], cancelled["token"], ended["id"])
    ]
    assert {answer.status_code for answer in answers} == {404}
    assert len({answer.text for answer in answers}) == 1


def test_a_closed_account_shares_nothing(
    client: TestClient, patient: User, engine: Engine
) -> None:
    code = make_code(client)
    with Session(engine) as session:
        session.get_one(User, patient.id).is_active = False
        session.commit()
    assert open_code(client, code["token"]).status_code == 404


def test_every_opening_is_in_the_patients_log(
    client: TestClient, patient: User, engine: Engine
) -> None:
    code = make_code(client)
    open_code(client, code["token"])
    open_code(client, code["token"])
    change(engine, code["id"], revoked_at=utcnow())
    open_code(client, code["token"])
    login(client, patient)
    entries = client.get(MY_AUDIT_URL, params={"others_only": True}).json()
    assert [(e["action"], e["outcome"], e["actor_name"]) for e in entries] == [
        ("card.open", "denied", None),
        ("card.open", "success", None),
        ("card.open", "success", None),
    ]
    assert all(code["token"] not in str(vars(row)) for row in audit_rows(engine))


def test_if_the_log_cannot_be_written_the_card_is_not_shown(
    client: TestClient, patient: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    code = make_code(client)

    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("log is down")

    monkeypatch.setattr(service.audit, "log", broken)
    with pytest.raises(RuntimeError):
        open_code(client, code["token"])


def test_one_code_cannot_flood_the_log(
    client: TestClient, patient: User, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "MAX_OPENINGS_PER_HOUR", 2)
    first, second = make_code(client), make_code(client)
    answers = [open_code(client, first["token"]).status_code for _ in range(4)]
    assert answers == [200, 200, 429, 429]
    assert open_code(client, second["token"]).status_code == 200
    opened = [row for row in audit_rows(engine) if row.action == "card.open"]
    assert len(opened) == 3


def test_a_patient_can_hold_only_a_few_working_codes(
    client: TestClient, patient: User
) -> None:
    codes = [make_code(client) for _ in range(service.MAX_ACTIVE_CODES)]
    refused = client.post(URL, json={})
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "TOO_MANY_CODES"
    client.post(f"{URL}/{codes[0]['id']}/revoke")
    make_code(client)


def test_a_profile_is_needed_first(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("patient"))
    response = client.post(URL, json={})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PROFILE_REQUIRED"
    assert client.get(URL).json() == []


def test_nobody_can_cancel_or_list_someone_elses_code(
    client: TestClient, make_user: MakeUser, patient: User
) -> None:
    code = make_code(client)
    login(client, make_user("patient", email="other@test.example"))
    create_profile(client)
    assert client.get(URL).json() == []
    assert client.post(f"{URL}/{code['id']}/revoke").status_code == 404
    assert client.post(f"{URL}/{uuid.uuid4()}/revoke").status_code == 404
    assert open_code(client, code["token"]).status_code == 200


@pytest.mark.parametrize("role", [role for role in ALL_ROLES if role != "patient"])
def test_only_patients_make_codes(
    client: TestClient, make_user: MakeUser, role: str
) -> None:
    login(client, make_user(role))
    for response in (
        client.post(URL, json={}),
        client.get(URL),
        client.post(f"{URL}/{uuid.uuid4()}/revoke"),
    ):
        assert response.status_code == 403


def test_making_codes_requires_login(client: TestClient) -> None:
    for response in (
        client.post(URL, json={}),
        client.get(URL),
        client.post(f"{URL}/{uuid.uuid4()}/revoke"),
    ):
        assert response.status_code == 401


def test_deleting_the_profile_deletes_its_codes() -> None:
    [key] = CardShare.__table__.c.patient_id.foreign_keys
    assert key.column.table is PatientProfile.__table__
    assert key.ondelete == "CASCADE"
