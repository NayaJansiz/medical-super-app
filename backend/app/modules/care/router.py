import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.modules.auth.deps import DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.care import service
from app.modules.care.schemas import (
    DoctorListItem,
    DoctorProfileOut,
    DoctorProfileUpdate,
    SlotCreate,
    SlotOut,
)

router = APIRouter(prefix="/api/v1")

DoctorOnly = Annotated[User, Depends(require_roles(Role.DOCTOR))]
PatientOnly = Annotated[User, Depends(require_roles(Role.PATIENT))]


@router.get("/doctors/me/profile", response_model=DoctorProfileOut)
def read_my_profile(doctor: DoctorOnly, db: DbSession) -> DoctorProfileOut:
    """Allowed: doctor (own profile)."""
    return service.read_my_profile(db, doctor)


@router.put("/doctors/me/profile", response_model=DoctorProfileOut)
def save_my_profile(
    payload: DoctorProfileUpdate, doctor: DoctorOnly, db: DbSession
) -> DoctorProfileOut:
    """Allowed: doctor. Creates the profile on first save."""
    return service.save_my_profile(db, doctor, payload)


@router.get("/doctors/me/slots", response_model=list[SlotOut])
def my_slots(
    doctor: DoctorOnly, db: DbSession, include_past: bool = False
) -> list[SlotOut]:
    """Allowed: doctor (own slots). Future slots unless include_past=true."""
    return service.list_my_slots(db, doctor, include_past=include_past)


@router.post("/doctors/me/slots", response_model=SlotOut, status_code=201)
def create_slot(payload: SlotCreate, doctor: DoctorOnly, db: DbSession) -> SlotOut:
    """Allowed: doctor. 15 to 120 minutes, in the future, no overlaps."""
    return service.create_slot(db, doctor, payload)


@router.delete("/doctors/me/slots/{slot_id}", status_code=204)
def delete_slot(slot_id: uuid.UUID, doctor: DoctorOnly, db: DbSession) -> Response:
    """Allowed: the doctor who owns the slot."""
    service.delete_slot(db, doctor, slot_id)
    return Response(status_code=204)


@router.get("/doctors", response_model=list[DoctorListItem])
def list_doctors(patient: PatientOnly, db: DbSession) -> list[DoctorListItem]:
    """Allowed: patient. Doctors that can be booked right now."""
    return service.list_doctors(db)


@router.get("/doctors/{doctor_id}/slots", response_model=list[SlotOut])
def open_slots(
    doctor_id: uuid.UUID, patient: PatientOnly, db: DbSession
) -> list[SlotOut]:
    """Allowed: patient. Future slots of one bookable doctor."""
    return service.list_open_slots(db, doctor_id)
