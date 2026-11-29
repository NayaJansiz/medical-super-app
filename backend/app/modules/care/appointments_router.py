import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.modules.auth.deps import DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.care import appointments as service
from app.modules.care.schemas import AppointmentCreate, AppointmentOut

router = APIRouter(prefix="/api/v1")

PatientOnly = Annotated[User, Depends(require_roles(Role.PATIENT))]
DoctorOnly = Annotated[User, Depends(require_roles(Role.DOCTOR))]
PatientOrDoctor = Annotated[User, Depends(require_roles(Role.PATIENT, Role.DOCTOR))]

StatusFilter = Literal["requested", "confirmed", "completed", "cancelled"]


@router.post("/appointments", response_model=AppointmentOut, status_code=201)
def request_appointment(
    payload: AppointmentCreate, patient: PatientOnly, db: DbSession
) -> AppointmentOut:
    """Allowed: patient. Books a slot as `requested`. A taken slot returns 409."""
    return service.book(db, patient, payload.slot_id)


@router.get("/appointments", response_model=list[AppointmentOut])
def my_appointments(
    actor: PatientOrDoctor,
    db: DbSession,
    status: StatusFilter | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AppointmentOut]:
    """Allowed: patient (own appointments) or doctor (appointments with them)."""
    return service.list_mine(db, actor, status=status, limit=limit, offset=offset)


@router.get("/appointments/{appointment_id}", response_model=AppointmentOut)
def read_appointment(
    appointment_id: uuid.UUID, actor: PatientOrDoctor, db: DbSession
) -> AppointmentOut:
    """Allowed: the patient or the doctor of this appointment."""
    return service.read(db, actor, appointment_id)


@router.post("/appointments/{appointment_id}/confirm", response_model=AppointmentOut)
def confirm_appointment(
    appointment_id: uuid.UUID, doctor: DoctorOnly, db: DbSession
) -> AppointmentOut:
    """Allowed: the doctor of this appointment. Adds a video link."""
    return service.transition(db, doctor, appointment_id, "confirm")


@router.post("/appointments/{appointment_id}/complete", response_model=AppointmentOut)
def complete_appointment(
    appointment_id: uuid.UUID, doctor: DoctorOnly, db: DbSession
) -> AppointmentOut:
    """Allowed: the doctor of this appointment. confirmed -> completed."""
    return service.transition(db, doctor, appointment_id, "complete")


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(
    appointment_id: uuid.UUID, actor: PatientOrDoctor, db: DbSession
) -> AppointmentOut:
    """Allowed: the patient or doctor of this appointment, before it starts."""
    return service.transition(db, actor, appointment_id, "cancel")
