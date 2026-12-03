import httpx
from fastapi.testclient import TestClient

from app.modules.auth.models import User
from tests.care_helpers import (
    APPOINTMENTS_URL,
    add_slot,
    book_slot,
    save_doctor_profile,
)
from tests.conftest import MakeUser
from tests.helpers import create_profile, login

INVOICES_URL = "/api/v1/invoices"
PAYMENTS_URL = "/api/v1/payments"


def make_appointment(
    client: TestClient,
    make_user: MakeUser,
    upto: str = "completed",
    doctor: User | None = None,
    patient: User | None = None,
    slot_hours: float = 24,
) -> tuple[User, User, str]:
    """Build a doctor, a patient and an appointment using the real endpoints.

    `upto` is the status to stop at: requested, confirmed, completed or cancelled.
    Pass an existing doctor or patient to reuse them. Returns
    (doctor, patient, appointment_id) with the doctor logged in.
    """
    if doctor is None:
        doctor = make_user("doctor", email="doctor@test.example")
    if patient is None:
        patient = make_user("patient", email="patient@test.example")
    login(client, doctor)
    if client.get("/api/v1/doctors/me/profile").status_code != 200:
        save_doctor_profile(client)
    slot = add_slot(client, start_hours=slot_hours)
    login(client, patient)
    if client.get("/api/v1/patients/me/profile").status_code != 200:
        create_profile(client)
    appointment = book_slot(client, slot)
    if upto == "cancelled":
        assert (
            client.post(f"{APPOINTMENTS_URL}/{appointment}/cancel").status_code == 200
        )
    login(client, doctor)
    if upto in ("confirmed", "completed"):
        confirm = client.post(f"{APPOINTMENTS_URL}/{appointment}/confirm")
        assert confirm.status_code == 200, confirm.text
    if upto == "completed":
        done = client.post(f"{APPOINTMENTS_URL}/{appointment}/complete")
        assert done.status_code == 200, done.text
    return doctor, patient, appointment


def issue(
    client: TestClient, appointment_id: str, amount: int = 50_000, **extra: object
) -> httpx.Response:
    body: dict[str, object] = {
        "appointment_id": appointment_id,
        "amount": amount,
        **extra,
    }
    return client.post(INVOICES_URL, json=body)
