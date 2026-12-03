"""Lab results: flags, ranges, confirmation and access rules."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.lab.models import ReferenceRange
from app.modules.lab.service import compute_flag, select_range
from app.scripts.seed import seed_lab
from tests.conftest import MakeUser
from tests.helpers import audit_rows, grant, login
from tests.lab_helpers import (
    ENTERED,
    MINE,
    RESULTS,
    TESTS,
    World,
    confirm_url,
    hours_ago,
    patient_results_url,
    result_body,
)


@pytest.fixture
def world(client: TestClient, engine: Engine, make_user: MakeUser) -> World:
    return World(client, engine, make_user)


# ---------- pure rules, table-driven with boundary values ----------


@pytest.mark.parametrize(
    ("value", "low", "high", "crit_low", "crit_high", "expected"),
    [
        (70, 70, 99, 40, 400, "normal"),  # on the low edge
        (99, 70, 99, 40, 400, "normal"),  # on the high edge
        (85, 70, 99, 40, 400, "normal"),
        (69.9, 70, 99, 40, 400, "low"),
        (99.1, 70, 99, 40, 400, "high"),
        (41, 70, 99, 40, 400, "low"),
        (40, 70, 99, 40, 400, "critical_low"),  # critical bound is critical
        (39, 70, 99, 40, 400, "critical_low"),
        (399, 70, 99, 40, 400, "high"),
        (400, 70, 99, 40, 400, "critical_high"),
        (401, 70, 99, 40, 400, "critical_high"),
        (5, 1, 10, None, None, "normal"),
        (0, 1, 10, None, None, "low"),
        (50, 1, 10, None, None, "high"),
        (5, None, None, None, None, "unknown"),
    ],
)
def test_compute_flag(
    value: float,
    low: float | None,
    high: float | None,
    crit_low: float | None,
    crit_high: float | None,
    expected: str,
) -> None:
    assert compute_flag(value, low, high, crit_low, crit_high) == expected


def _range(sex: str, lo_age: int, hi_age: int, low: float = 1) -> ReferenceRange:
    return ReferenceRange(
        id=uuid.uuid4(),
        sex=sex,
        age_min_years=lo_age,
        age_max_years=hi_age,
        low=low,
        high=low + 1,
    )


def test_select_range_prefers_sex_then_narrowest_band() -> None:
    any_wide = _range("any", 0, 120, low=1)
    male = _range("male", 18, 120, low=2)
    male_narrow = _range("male", 18, 40, low=3)
    ranges = [any_wide, male, male_narrow]
    assert select_range(ranges, "male", 30) is male_narrow
    assert select_range(ranges, "male", 60) is male
    assert select_range(ranges, "female", 30) is any_wide
    assert select_range([male], "female", 30) is None
    assert select_range([male], "male", 17) is None
    assert select_range([male], "male", 18) is male  # band edges are inclusive
    assert select_range([male], "male", 120) is male


# ---------- catalogue ----------


def test_catalogue_lists_seeded_tests_with_ranges(world: World) -> None:
    login(world.client, world.patient)
    tests = world.client.get(TESTS).json()
    codes = {t["code"] for t in tests}
    assert {"GLU", "HGB", "WBC", "CREA", "K"} <= codes
    hgb = next(t for t in tests if t["code"] == "HGB")
    assert hgb["verification_status"] == "unverified"
    assert {r["sex"] for r in hgb["ranges"]} == {"male", "female", "any"}
    assert "Informational only" in hgb["notice"]


def test_seed_lab_is_idempotent_and_synthetic(engine: Engine) -> None:
    with Session(engine) as session:
        assert seed_lab(session) > 0
        assert seed_lab(session) == 0
        ranges = session.scalars(select(ReferenceRange)).all()
    assert ranges and all(r.is_synthetic for r in ranges)
    assert all(r.verification_status == "unverified" for r in ranges)


# ---------- entering results ----------


def test_flag_is_computed_by_the_server(world: World) -> None:
    low = world.enter(value=12.0, sex="male")  # male range 13.5 to 17.5
    assert low["flag"] == "low"
    assert (low["reference_low"], low["reference_high"]) == (13.5, 17.5)
    normal = world.enter(value=12.0, sex="female")  # female range 12.0 to 15.5
    assert normal["flag"] == "normal"
    critical = world.enter(value=6.0, sex="male")
    assert critical["flag"] == "critical_low"
    assert low["is_synthetic"] is True


def test_no_matching_range_gives_unknown(world: World) -> None:
    result = world.enter(test_id=world.glu, value=90, age_years=10)  # GLU starts at 18
    assert result["flag"] == "unknown"
    assert result["reference_low"] is None


def test_client_cannot_set_the_flag(world: World) -> None:
    login(world.client, world.lab)
    body = result_body(world.patient.email, world.hgb, value=12.0) | {
        "flag": "normal",
        "confirmed": True,
    }
    response = world.client.post(RESULTS, json=body)
    assert response.status_code == 201
    assert response.json()["flag"] == "low"
    assert response.json()["confirmed"] is False


@pytest.mark.parametrize(
    "changes",
    [
        {"value": -1},
        {"value": 2_000_000},
        {"age_years": 121},
        {"age_years": -1},
        {"sex": "other"},
        {"taken_at": "2999-01-01T00:00:00+00:00"},
        {"taken_at": "2026-01-01T00:00:00"},  # no timezone
        {"test_id": "not-a-uuid"},
        {"patient_email": "not-an-email"},
    ],
)
def test_validation_failures(world: World, changes: dict[str, object]) -> None:
    login(world.client, world.lab)
    body = result_body(world.patient.email, world.hgb) | changes
    response = world.client.post(RESULTS, json=body)
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_test_is_404(world: World) -> None:
    login(world.client, world.lab)
    body = result_body(world.patient.email, str(uuid.uuid4()))
    assert world.client.post(RESULTS, json=body).status_code == 404


def test_unknown_or_non_patient_email_is_404_and_audited(
    world: World, engine: Engine
) -> None:
    world.make_user("doctor", "doctor@test.example")
    login(world.client, world.lab)
    for email in ("nobody@test.example", "doctor@test.example"):
        response = world.client.post(RESULTS, json=result_body(email, world.hgb))
        assert response.status_code == 404
        assert response.json()["error"]["message"] == "Patient not found."
    denied = [
        r
        for r in audit_rows(engine)
        if r.action == "lab.result.create" and r.outcome == "denied"
    ]
    assert len(denied) == 2


def test_patient_without_profile_is_404(world: World) -> None:
    world.make_user("patient", "noprofile@test.example")
    login(world.client, world.lab)
    body = result_body("noprofile@test.example", world.hgb)
    assert world.client.post(RESULTS, json=body).status_code == 404


# ---------- confirmation and visibility ----------


def test_patient_sees_only_confirmed_results(world: World) -> None:
    pending = world.enter(value=14.0)
    login(world.client, world.patient)
    assert world.client.get(MINE).json() == []
    world.confirm(pending["id"])
    login(world.client, world.patient)
    rows = world.client.get(MINE).json()
    assert [r["id"] for r in rows] == [pending["id"]]
    assert rows[0]["confirmed"] is True


def test_confirmed_result_is_still_unverified_while_range_is_unverified(
    world: World,
) -> None:
    created = world.enter()
    assert created["unverified"] is True
    confirmed = world.confirm(created["id"])
    assert confirmed["unverified"] is True  # seeded ranges are unverified
    assert "Informational only" in confirmed["notice"]


def test_verified_range_and_confirmation_clear_the_label(
    world: World, engine: Engine
) -> None:
    with Session(engine) as session:
        session.execute(update(ReferenceRange).values(verification_status="verified"))
        session.commit()
    created = world.enter()
    assert created["unverified"] is True  # not confirmed yet
    assert world.confirm(created["id"])["unverified"] is False


def test_confirm_twice_is_409(world: World) -> None:
    created = world.enter()
    world.confirm(created["id"])
    login(world.client, world.lab)
    response = world.client.post(confirm_url(created["id"]))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_CONFIRMED"


def test_confirm_unknown_result_is_404(world: World) -> None:
    login(world.client, world.lab)
    assert world.client.post(confirm_url(str(uuid.uuid4()))).status_code == 404


def test_entered_list_is_per_lab_user(world: World) -> None:
    mine = world.enter()
    other = world.make_user("lab_staff", "lab2@test.example")
    login(world.client, other)
    assert world.client.get(ENTERED).json() == []
    login(world.client, world.lab)
    ids = [r["id"] for r in world.client.get(ENTERED).json()]
    assert ids == [mine["id"]]


# ---------- doctors, consent and IDOR ----------


def test_doctor_with_consent_reads_confirmed_results_and_it_is_audited(
    world: World, engine: Engine
) -> None:
    doctor = world.make_user("doctor", "doctor@test.example")
    confirmed = world.enter()
    world.enter(value=15.0)  # stays unconfirmed
    world.confirm(confirmed["id"])
    login(world.client, world.patient)
    grant(world.client, doctor)
    login(world.client, doctor)
    response = world.client.get(patient_results_url(world.patient_id))
    assert response.status_code == 200
    assert [r["id"] for r in response.json()] == [confirmed["id"]]
    rows = [r for r in audit_rows(engine) if r.action == "lab.read"]
    assert rows and rows[-1].actor_id == doctor.id
    assert str(rows[-1].patient_id) == world.patient_id
    assert rows[-1].outcome == "success"


def test_doctor_without_consent_gets_404_and_a_denied_row(
    world: World, engine: Engine
) -> None:
    doctor = world.make_user("doctor", "doctor@test.example")
    world.confirm(world.enter()["id"])
    login(world.client, doctor)
    response = world.client.get(patient_results_url(world.patient_id))
    assert response.status_code == 404
    denied = [r for r in audit_rows(engine) if r.action == "lab.read"]
    assert denied[-1].outcome == "denied"


def test_revoked_consent_stops_access(world: World) -> None:
    doctor = world.make_user("doctor", "doctor@test.example")
    world.confirm(world.enter()["id"])
    login(world.client, world.patient)
    consent_id = grant(world.client, doctor)
    login(world.client, doctor)
    assert world.client.get(patient_results_url(world.patient_id)).status_code == 200
    login(world.client, world.patient)
    assert world.client.post(f"/api/v1/consents/{consent_id}/revoke").status_code == 200
    login(world.client, doctor)
    assert world.client.get(patient_results_url(world.patient_id)).status_code == 404


def test_another_patient_cannot_read_my_results(world: World) -> None:
    world.confirm(world.enter()["id"])
    other = world.make_user("patient", "other@test.example")
    login(world.client, other)
    response = world.client.get(patient_results_url(world.patient_id))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_my_results_for_patient_without_profile_is_empty(world: World) -> None:
    other = world.make_user("patient", "fresh@test.example")
    login(world.client, other)
    assert world.client.get(MINE).json() == []


def test_audit_detail_never_holds_the_value(world: World, engine: Engine) -> None:
    created = world.enter(value=13.37)
    world.confirm(created["id"])
    with Session(engine) as session:
        rows = session.scalars(
            select(AuditLog).where(AuditLog.action.like("lab.%"))
        ).all()
    assert rows
    assert all("13.37" not in (r.detail or "") for r in rows)
    assert {r.action for r in rows} >= {"lab.result.create", "lab.result.confirm"}


def test_old_results_keep_their_flag_when_ranges_change(
    world: World, engine: Engine
) -> None:
    created = world.enter(value=12.0)  # low for a male
    with Session(engine) as session:
        session.execute(update(ReferenceRange).values(low=1, high=99))
        session.commit()
    world.confirm(created["id"])
    login(world.client, world.patient)
    row = world.client.get(MINE).json()[0]
    assert row["flag"] == "low"
    assert row["reference_low"] == 13.5
    assert hours_ago()  # helper stays importable
