import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.deps import DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.readings import service
from app.modules.readings.schemas import (
    AttentionOut,
    PatientReadingsOut,
    ReadingCreate,
    ReadingOut,
)

router = APIRouter(prefix="/api/v1")

PatientOnly = Annotated[User, Depends(require_roles(Role.PATIENT))]
DoctorOnly = Annotated[User, Depends(require_roles(Role.DOCTOR))]


@router.post("/patients/me/readings", response_model=ReadingOut, status_code=201)
def add_reading(
    payload: ReadingCreate, patient: PatientOnly, db: DbSession
) -> ReadingOut:
    """Allowed: patient, for their own record."""
    return service.add(db, patient, payload)


@router.get("/patients/me/readings", response_model=list[ReadingOut])
def my_readings(patient: PatientOnly, db: DbSession) -> list[ReadingOut]:
    """Allowed: patient. The latest 200, newest first."""
    return service.list_own(db, patient)


@router.delete("/patients/me/readings/{reading_id}", status_code=204)
def remove_reading(reading_id: uuid.UUID, patient: PatientOnly, db: DbSession) -> None:
    """Allowed: the patient who added it."""
    service.remove(db, patient, reading_id)


@router.get("/patients/{patient_id}/readings", response_model=PatientReadingsOut)
def read_readings(
    patient_id: uuid.UUID, doctor: DoctorOnly, db: DbSession
) -> PatientReadingsOut:
    """Allowed: a doctor with an active records:read consent."""
    return service.read(db, doctor, patient_id)


@router.get("/readings/attention", response_model=list[AttentionOut])
def readings_attention(doctor: DoctorOnly, db: DbSession) -> list[AttentionOut]:
    """Allowed: doctor. Only patients whose consent is active right now."""
    return service.attention(db, doctor)
