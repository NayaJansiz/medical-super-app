from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

DOCTOR_PROFILE_URL = "/api/v1/doctors/me/profile"
MY_SLOTS_URL = "/api/v1/doctors/me/slots"
DOCTORS_URL = "/api/v1/doctors"


def at(hours: float) -> datetime:
    """A moment `hours` from now, rounded to the minute, in UTC."""
    return (datetime.now(UTC) + timedelta(hours=hours)).replace(second=0, microsecond=0)


def slot_body(start_hours: float = 24, minutes: int = 30) -> dict[str, str]:
    start = at(start_hours)
    return {
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(minutes=minutes)).isoformat(),
    }


def save_doctor_profile(client: TestClient, specialty: str = "Cardiology") -> str:
    """Log in as a doctor first. Returns the doctor_id."""
    response = client.put(DOCTOR_PROFILE_URL, json={"specialty": specialty})
    assert response.status_code == 200, response.text
    return str(response.json()["id"])


def add_slot(client: TestClient, start_hours: float = 24, minutes: int = 30) -> str:
    """Log in as a doctor with a profile first. Returns the slot id."""
    response = client.post(MY_SLOTS_URL, json=slot_body(start_hours, minutes))
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def slots_url(doctor_id: str) -> str:
    return f"{DOCTORS_URL}/{doctor_id}/slots"


APPOINTMENTS_URL = "/api/v1/appointments"


def book_slot(client: TestClient, slot_id: str) -> str:
    """Log in as a patient with a profile first. Returns the appointment id."""
    response = client.post(APPOINTMENTS_URL, json={"slot_id": slot_id})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])
