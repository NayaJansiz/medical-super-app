"""Invoices and the payments ledger: the flow, the rules, privacy and audit."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.billing.models import Invoice, Payment
from app.modules.records.models import PatientProfile
from tests.billing_helpers import INVOICES_URL, PAYMENTS_URL, issue, make_appointment
from tests.conftest import MakeUser
from tests.helpers import login


def audit_rows(engine: Engine) -> list[AuditLog]:
    with Session(engine) as session:
        return list(session.scalars(select(AuditLog).order_by(AuditLog.at)))


# --------------------------------------------------------------- issuing


def test_doctor_issues_an_invoice_for_a_completed_appointment(
    client: TestClient, make_user: MakeUser
) -> None:
    doctor, patient, appt = make_appointment(client, make_user)
    response = issue(client, appt, 75_000, description="  Consultation  ")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "issued"
    assert body["amount"] == 75_000
    assert body["currency"] == "SYP"  # default
    assert body["description"] == "Consultation"  # trimmed
    assert body["appointment_id"] == appt
    assert body["doctor_name"] == doctor.full_name
    assert body["patient_name"] == patient.full_name
    assert body["paid_at"] is None
    assert set(body) == {
        "id",
        "appointment_id",
        "status",
        "amount",
        "currency",
        "description",
        "doctor_name",
        "patient_name",
        "issued_at",
        "paid_at",
    }


@pytest.mark.parametrize("upto", ["requested", "confirmed", "cancelled"])
def test_only_a_completed_appointment_can_be_invoiced(
    client: TestClient, make_user: MakeUser, upto: str
) -> None:
    _, _, appt = make_appointment(client, make_user, upto=upto)
    response = issue(client, appt)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "APPOINTMENT_NOT_COMPLETED"


def test_one_invoice_per_appointment(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    _, _, appt = make_appointment(client, make_user)
    assert issue(client, appt).status_code == 201
    again = issue(client, appt, 1)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "INVOICE_EXISTS"
    with Session(engine) as session:
        assert len(session.scalars(select(Invoice)).all()) == 1


def test_database_refuses_a_second_invoice_for_one_appointment(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    """The one-invoice rule is a database constraint, not just code."""
    _, _, appt = make_appointment(client, make_user)
    issue(client, appt)
    with Session(engine) as session:
        first = session.scalar(select(Invoice))
        assert first is not None
        session.add(
            Invoice(
                appointment_id=first.appointment_id,
                patient_id=first.patient_id,
                doctor_id=first.doctor_id,
                amount=1,
                currency="SYP",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_another_doctor_cannot_invoice_the_appointment(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    _, patient, appt = make_appointment(client, make_user)
    intruder = make_user("doctor", email="intruder@test.example")
    login(client, intruder)
    response = issue(client, appt)
    assert response.status_code == 404
    with Session(engine) as session:
        assert session.scalar(select(Invoice)) is None
        profile = session.scalar(
            select(PatientProfile).where(PatientProfile.user_id == patient.id)
        )
        assert profile is not None
        denied = [r for r in audit_rows(engine) if r.outcome == "denied"]
    assert [(r.action, r.actor_id, r.patient_id) for r in denied] == [
        ("invoice.create", intruder.id, profile.id)
    ]


def test_unknown_appointment_is_not_found(
    client: TestClient, make_user: MakeUser
) -> None:
    make_appointment(client, make_user)
    assert issue(client, str(uuid.uuid4())).status_code == 404


@pytest.mark.parametrize(
    "extra",
    [
        {"amount": 0},
        {"amount": -5},
        {"amount": 1.5},
        {"amount": "100"},
        {"amount": 1_000_000_001},
        {"amount": None},
        {"currency": "syp"},
        {"currency": "SYPP"},
        {"currency": "US"},
        {"description": "x" * 201},
    ],
)
def test_invalid_input_is_rejected(
    client: TestClient, make_user: MakeUser, extra: dict[str, object]
) -> None:
    _, _, appt = make_appointment(client, make_user)
    body: dict[str, object] = {"appointment_id": appt, "amount": 100, **extra}
    response = client.post(INVOICES_URL, json=body)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_amount_is_required_and_limits_are_inclusive(
    client: TestClient, make_user: MakeUser
) -> None:
    _, _, appt = make_appointment(client, make_user)
    assert client.post(INVOICES_URL, json={"appointment_id": appt}).status_code == 400
    assert issue(client, appt, 1_000_000_000, currency="USD").status_code == 201


# ----------------------------------------------------- who can see what


def test_patient_sees_only_their_own_invoices(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    doctor, owner, appt = make_appointment(client, make_user)
    invoice_id = issue(client, appt).json()["id"]
    stranger = make_user("patient", email="stranger@test.example")

    login(client, owner)
    assert client.get(f"{INVOICES_URL}/{invoice_id}").status_code == 200
    assert [i["id"] for i in client.get(INVOICES_URL).json()] == [invoice_id]

    login(client, stranger)
    foreign = client.get(f"{INVOICES_URL}/{invoice_id}")
    missing = client.get(f"{INVOICES_URL}/{uuid.uuid4()}")
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()  # not yours and not there look the same
    assert client.get(INVOICES_URL).json() == []

    with Session(engine) as session:
        profile = session.scalar(
            select(PatientProfile).where(PatientProfile.user_id == owner.id)
        )
        assert profile is not None
    denied = [r for r in audit_rows(engine) if r.outcome == "denied"]
    assert denied[0].actor_id == stranger.id
    assert denied[0].patient_id == profile.id  # the owner can see this attempt
    del doctor


def test_doctors_see_only_the_invoices_they_issued(
    client: TestClient, make_user: MakeUser
) -> None:
    doctor, _, appt = make_appointment(client, make_user)
    invoice_id = issue(client, appt).json()["id"]
    other = make_user("doctor", email="other@test.example")
    login(client, doctor)
    assert [i["id"] for i in client.get(INVOICES_URL).json()] == [invoice_id]
    login(client, other)
    assert client.get(INVOICES_URL).json() == []
    assert client.get(f"{INVOICES_URL}/{invoice_id}").status_code == 404


def test_status_filter(client: TestClient, make_user: MakeUser) -> None:
    doctor, patient, first = make_appointment(client, make_user)
    first_id = issue(client, first).json()["id"]
    _, _, second = make_appointment(
        client, make_user, doctor=doctor, patient=patient, slot_hours=48
    )
    second_id = issue(client, second).json()["id"]
    assert client.post(f"{INVOICES_URL}/{first_id}/pay").status_code == 200
    assert [i["id"] for i in client.get(f"{INVOICES_URL}?status=paid").json()] == [
        first_id
    ]
    assert [i["id"] for i in client.get(f"{INVOICES_URL}?status=issued").json()] == [
        second_id
    ]
    assert client.get(f"{INVOICES_URL}?status=void").status_code == 400


# ---------------------------------------------------------------- paying


def test_doctor_records_a_cash_payment(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    doctor, patient, appt = make_appointment(client, make_user)
    invoice_id = issue(client, appt, 60_000, currency="USD").json()["id"]

    paid = client.post(f"{INVOICES_URL}/{invoice_id}/pay")
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
    assert paid.json()["paid_at"] is not None

    ledger = client.get(PAYMENTS_URL).json()
    assert len(ledger) == 1
    assert ledger[0]["invoice_id"] == invoice_id
    assert (ledger[0]["amount"], ledger[0]["currency"], ledger[0]["method"]) == (
        60_000,
        "USD",
        "cash",
    )

    login(client, patient)  # the patient sees the new status
    assert client.get(f"{INVOICES_URL}/{invoice_id}").json()["status"] == "paid"
    with Session(engine) as session:
        payment = session.scalar(select(Payment))
        assert payment is not None
        assert payment.recorded_by_id == doctor.id


def test_an_invoice_cannot_be_paid_twice(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    _, _, appt = make_appointment(client, make_user)
    invoice_id = issue(client, appt).json()["id"]
    assert client.post(f"{INVOICES_URL}/{invoice_id}/pay").status_code == 200
    second = client.post(f"{INVOICES_URL}/{invoice_id}/pay")
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ALREADY_PAID"
    with Session(engine) as session:
        assert len(session.scalars(select(Payment)).all()) == 1


def test_database_refuses_a_second_payment_for_one_invoice(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    """The pay-once rule is a database constraint, so two clicks cannot both win."""
    _, _, appt = make_appointment(client, make_user)
    invoice_id = issue(client, appt).json()["id"]
    client.post(f"{INVOICES_URL}/{invoice_id}/pay")
    with Session(engine) as session:
        first = session.scalar(select(Payment))
        assert first is not None
        session.add(
            Payment(
                invoice_id=first.invoice_id,
                amount=first.amount,
                currency=first.currency,
                recorded_by_id=first.recorded_by_id,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_only_the_issuing_doctor_can_pay_or_see_the_ledger(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    _, patient, appt = make_appointment(client, make_user)
    invoice_id = issue(client, appt).json()["id"]
    other = make_user("doctor", email="other@test.example")

    login(client, patient)
    assert client.post(f"{INVOICES_URL}/{invoice_id}/pay").status_code == 403
    assert client.get(PAYMENTS_URL).status_code == 403

    login(client, other)
    assert client.post(f"{INVOICES_URL}/{invoice_id}/pay").status_code == 404

    with Session(engine) as session:
        invoice = session.scalar(select(Invoice))
        assert invoice is not None and invoice.status == "issued"
        assert session.scalar(select(Payment)) is None


def test_ledger_shows_only_my_own_payments(
    client: TestClient, make_user: MakeUser
) -> None:
    doctor_a, _, appt_a = make_appointment(
        client, make_user, doctor=make_user("doctor", email="a@test.example")
    )
    invoice_a = issue(client, appt_a).json()["id"]
    client.post(f"{INVOICES_URL}/{invoice_a}/pay")
    doctor_b, _, appt_b = make_appointment(
        client,
        make_user,
        doctor=make_user("doctor", email="b@test.example"),
        patient=make_user("patient", email="p2@test.example"),
    )
    invoice_b = issue(client, appt_b).json()["id"]
    client.post(f"{INVOICES_URL}/{invoice_b}/pay")
    assert [p["invoice_id"] for p in client.get(PAYMENTS_URL).json()] == [invoice_b]
    login(client, doctor_a)
    assert [p["invoice_id"] for p in client.get(PAYMENTS_URL).json()] == [invoice_a]
    del doctor_b


# ----------------------------------------------------------------- audit


def test_every_step_is_audited_without_free_text(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    doctor, patient, appt = make_appointment(client, make_user)
    secret = "private-billing-note-xyz"
    invoice_id = issue(client, appt, description=secret).json()["id"]
    client.get(f"{INVOICES_URL}/{invoice_id}")
    client.post(f"{INVOICES_URL}/{invoice_id}/pay")

    rows = [r for r in audit_rows(engine) if r.action.startswith("invoice.")]
    assert [(r.action, r.outcome, r.actor_id) for r in rows] == [
        ("invoice.create", "success", doctor.id),
        ("invoice.read", "success", doctor.id),
        ("invoice.pay", "success", doctor.id),
    ]
    with Session(engine) as session:
        profile = session.scalar(
            select(PatientProfile).where(PatientProfile.user_id == patient.id)
        )
        assert profile is not None
    assert all(r.patient_id == profile.id for r in rows)
    assert not any(secret in str(vars(r)) for r in audit_rows(engine))
