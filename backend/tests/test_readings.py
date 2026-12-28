"""Home readings: who can write and read them, and which need attention."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.roles import ALL_ROLES
from app.modules.readings import service
from app.modules.readings.flags import flags
from app.modules.readings.models import Reading
from tests.conftest import MakeUser
from tests.helpers import (
    CONSENTS_URL,
    audit_rows,
    create_profile,
    expire_consent,
    grant,
    login,
)

MINE = "/api/v1/patients/me/readings"
ATTENTION = "/api/v1/readings/attention"


def ago(**time: float) -> str:
    return (datetime.now(UTC) - timedelta(**time)).isoformat()


def body(kind: str, value: float, lower: float | None = None, **time: float) -> Any:
    return {
        "kind": kind,
        "value": value,
        "diastolic": lower,
        "measured_at": ago(**time),
    }


def add(client: TestClient, *args: Any, **time: float) -> dict[str, Any]:
    response = client.post(MINE, json=body(*args, **time))
    assert response.status_code == 201, response.text
    return dict(response.json())


@pytest.fixture
def doctor(make_user: MakeUser) -> User:
    return make_user("doctor")


@pytest.fixture
def patient(client: TestClient, make_user: MakeUser) -> User:
    user = make_user("patient")
    login(client, user)
    create_profile(client)
    return user


def my_id(client: TestClient) -> str:
    return str(client.get("/api/v1/patients/me/profile").json()["id"])


@pytest.mark.parametrize(
    ("args", "flag"),
    [
        (("blood_pressure", 180, 120), None),
        (("blood_pressure", 181, 80), "pressure_very_high"),
        (("blood_pressure", 170, 121), "pressure_very_high"),
        (("blood_sugar", 70), None),
        (("blood_sugar", 69.9), "sugar_low"),
        (("blood_sugar", 250), None),
        (("blood_sugar", 251), "sugar_very_high"),
        (("weight", 150), None),
    ],
)
def test_the_limits(
    client: TestClient, patient: User, args: tuple[Any, ...], flag: str | None
) -> None:
    assert add(client, *args)["flag"] == flag
    assert client.get(MINE).json()[0]["flag"] == flag


@pytest.mark.parametrize(
    ("before", "after", "hours", "flag"),
    [
        (70, 72.1, 71, "weight_gain"),
        (70.1, 72.1, 71, None),  # exactly 2 kg
        (70, 72.1, 73, None),  # slower than 3 days
        (72.1, 70, 24, None),  # lost, not gained
    ],
)
def test_fast_weight_gain(
    client: TestClient,
    patient: User,
    before: float,
    after: float,
    hours: float,
    flag: str | None,
) -> None:
    add(client, "weight", before, hours=hours)
    # Another kind in between makes no difference.
    add(client, "blood_sugar", 100, hours=1)
    assert add(client, "weight", after)["flag"] == flag
    assert client.get(MINE).json()[0]["flag"] == flag


def test_a_weight_added_late_is_compared_by_when_it_was_measured() -> None:
    now = datetime.now(UTC)
    late, first = (
        Reading(id=uuid.uuid4(), kind="weight", value=value, measured_at=at)
        for value, at in ((75, now), (70, now - timedelta(days=1)))
    )
    assert flags([late, first]) == {late.id: "weight_gain", first.id: None}


@pytest.mark.parametrize(
    "wrong",
    [
        body("blood_pressure", 120),
        body("blood_pressure", 80, 120),
        body("blood_pressure", 12, 8),
        body("blood_sugar", 5.5),  # mmol/L by mistake
        body("blood_sugar", 100, 80),
        body("weight", 0),
        body("weight", 1000),
        body("height", 170),
        body("weight", 70, hours=-1),
        body("weight", 70, days=366),
        {"kind": "weight", "value": 70, "measured_at": "2026-12-01T10:00:00"},
    ],
)
def test_impossible_readings_are_refused(
    client: TestClient, patient: User, wrong: dict[str, Any]
) -> None:
    assert client.post(MINE, json=wrong).status_code == 400
    assert client.get(MINE).json() == []


def test_newest_first_and_removing_one(client: TestClient, patient: User) -> None:
    old = add(client, "weight", 70, days=9)
    new = add(client, "weight", 71)
    assert [r["id"] for r in client.get(MINE).json()] == [new["id"], old["id"]]
    assert client.delete(f"{MINE}/{new['id']}").status_code == 204
    assert client.delete(f"{MINE}/{new['id']}").status_code == 404
    assert [r["id"] for r in client.get(MINE).json()] == [old["id"]]


def test_nobody_removes_someone_elses_reading(
    client: TestClient, make_user: MakeUser, patient: User
) -> None:
    reading = add(client, "weight", 70)
    login(client, make_user("patient", email="other@test.example"))
    create_profile(client)
    assert client.delete(f"{MINE}/{reading['id']}").status_code == 404
    assert client.get(MINE).json() == []


def test_a_profile_is_needed_first(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("patient"))
    assert client.get(MINE).json() == []
    response = client.post(MINE, json=body("weight", 70))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PROFILE_REQUIRED"


def test_too_many_in_a_day(
    client: TestClient, patient: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "MAX_PER_DAY", 1)
    add(client, "weight", 70, days=5)
    assert client.post(MINE, json=body("weight", 70)).status_code == 429


def test_a_doctor_reads_them_only_while_the_consent_is_active(
    client: TestClient, patient: User, doctor: User, engine: Engine
) -> None:
    add(client, "blood_sugar", 60)
    url = f"/api/v1/patients/{my_id(client)}/readings"
    login(client, doctor)
    assert client.get(url).status_code == 404
    assert client.get(ATTENTION).json() == []

    login(client, patient)
    consent = grant(client, doctor)
    login(client, doctor)
    seen = client.get(url)
    assert seen.status_code == 200
    assert seen.json()["patient_name"] == "Test patient"
    assert [r["value"] for r in seen.json()["readings"]] == [60]
    assert len(client.get(ATTENTION).json()) == 1

    expire_consent(engine, consent)
    assert client.get(url).status_code == 404
    assert client.get(ATTENTION).json() == []


def test_cancelling_the_consent_empties_the_doctors_list(
    client: TestClient, patient: User, doctor: User
) -> None:
    add(client, "blood_sugar", 60)
    consent = grant(client, doctor)
    client.post(f"{CONSENTS_URL}/{consent}/revoke")
    login(client, doctor)
    assert client.get(ATTENTION).json() == []


def test_the_list_holds_only_flagged_readings_of_the_last_two_weeks(
    client: TestClient, make_user: MakeUser, patient: User, doctor: User
) -> None:
    add(client, "blood_sugar", 60, days=15)
    add(client, "blood_sugar", 61, days=2)
    add(client, "blood_sugar", 100)
    grant(client, doctor)
    grant(client, doctor, scope="records:write")  # still one patient
    login(client, make_user("patient", email="calm@test.example"))
    create_profile(client)
    add(client, "blood_sugar", 100)
    grant(client, doctor)
    login(client, make_user("patient", email="recent@test.example"))
    create_profile(client)
    add(client, "blood_pressure", 190, 100, days=1)
    grant(client, doctor)

    login(client, doctor)
    listed = client.get(ATTENTION).json()
    # The newest problem comes first.
    assert [[r["value"] for r in p["readings"]] for p in listed] == [[190], [61]]


def test_the_patient_sees_who_looked(
    client: TestClient, patient: User, doctor: User, engine: Engine
) -> None:
    add(client, "blood_sugar", 60)
    url = f"/api/v1/patients/{my_id(client)}/readings"
    grant(client, doctor)
    login(client, doctor)
    client.get(ATTENTION)
    client.get(ATTENTION)  # within the hour: not logged again
    client.get(url)
    rows = [r.action for r in audit_rows(engine) if r.actor_id == doctor.id]
    assert rows == ["reading.attention", "reading.read"]


@pytest.mark.parametrize("role", ALL_ROLES)
def test_role_by_endpoint_matrix(
    client: TestClient, make_user: MakeUser, role: str
) -> None:
    login(client, make_user(role))
    missing = uuid.uuid4()
    patient, doctor = role == "patient", role == "doctor"
    # 409 and 404 mean the role may try.
    for response, allowed, status in (
        (client.post(MINE, json=body("weight", 70)), patient, 409),
        (client.get(MINE), patient, 200),
        (client.delete(f"{MINE}/{missing}"), patient, 404),
        (client.get(f"/api/v1/patients/{missing}/readings"), doctor, 404),
        (client.get(ATTENTION), doctor, 200),
    ):
        assert response.status_code == (status if allowed else 403)


def test_signing_in_is_required(client: TestClient) -> None:
    assert client.get(MINE).status_code == 401
    assert client.get(ATTENTION).status_code == 401


def test_readings_of_synthetic_people_are_synthetic(
    client: TestClient, patient: User, engine: Engine
) -> None:
    reading = add(client, "weight", 70)
    with Session(engine) as session:
        assert session.get_one(Reading, uuid.UUID(reading["id"])).is_synthetic
