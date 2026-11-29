"""Appointment booking and its state machine. No HTTP here.

Who can do what:
    request   patient   -> requested
    confirm   doctor    requested -> confirmed (a video link is attached)
    complete  doctor    confirmed -> completed
    cancel    patient or doctor, from requested or confirmed, before the slot starts

An appointment never gives the doctor access to the patient's record.
That stays with consent.
"""

import secrets
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.core.config import jitsi_base_url
from app.core.errors import AppError
from app.core.timeutil import as_utc, utcnow
from app.modules.audit import service as audit
from app.modules.audit.models import Outcome
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.care.models import (
    Appointment,
    AppointmentStatus,
    AvailabilitySlot,
    DoctorProfile,
)
from app.modules.care.schemas import AppointmentOut
from app.modules.care.service import _bookable_doctor, get_profile_by_user
from app.modules.records.models import PatientProfile
from app.modules.records.service import get_profile_by_user as get_patient_profile

Status = AppointmentStatus


@dataclass(frozen=True)
class Transition:
    allowed_from: frozenset[str]
    to: AppointmentStatus
    roles: frozenset[str]
    action: str


TRANSITIONS: dict[str, Transition] = {
    "confirm": Transition(
        frozenset({Status.REQUESTED.value}),
        Status.CONFIRMED,
        frozenset({Role.DOCTOR.value}),
        "appointment.confirm",
    ),
    "complete": Transition(
        frozenset({Status.CONFIRMED.value}),
        Status.COMPLETED,
        frozenset({Role.DOCTOR.value}),
        "appointment.complete",
    ),
    "cancel": Transition(
        frozenset({Status.REQUESTED.value, Status.CONFIRMED.value}),
        Status.CANCELLED,
        frozenset({Role.PATIENT.value, Role.DOCTOR.value}),
        "appointment.cancel",
    ),
}

SLOT_TAKEN = AppError(409, "SLOT_UNAVAILABLE", "This slot is no longer available.")
NOT_FOUND = AppError(404, "NOT_FOUND", "Appointment not found.")


def new_jitsi_url() -> str:
    return f"{jitsi_base_url()}/msa-{secrets.token_urlsafe(16)}"


_DoctorUser = aliased(User)
_PatientUser = aliased(User)


def _query() -> Any:
    return (
        select(
            Appointment,
            AvailabilitySlot,
            DoctorProfile,
            _DoctorUser.full_name,
            _PatientUser.full_name,
        )
        .join(AvailabilitySlot, AvailabilitySlot.id == Appointment.slot_id)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_id)
        .join(_DoctorUser, _DoctorUser.id == DoctorProfile.user_id)
        .join(PatientProfile, PatientProfile.id == Appointment.patient_id)
        .join(_PatientUser, _PatientUser.id == PatientProfile.user_id)
    )


def _out(row: Any) -> AppointmentOut:
    appointment, slot, doctor, doctor_name, patient_name = row
    shows_link = appointment.status in (Status.CONFIRMED.value, Status.COMPLETED.value)
    return AppointmentOut(
        id=appointment.id,
        status=appointment.status,
        slot_id=slot.id,
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
        doctor_id=doctor.id,
        doctor_name=doctor_name,
        specialty=doctor.specialty,
        patient_name=patient_name,
        jitsi_url=appointment.jitsi_url if shows_link else None,
        created_at=appointment.created_at,
    )


def _party_filter(
    db: Session, actor: User
) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    """(patient_profile_id, doctor_profile_id) that this actor may act as."""
    if actor.role == Role.PATIENT.value:
        profile = get_patient_profile(db, actor.id)
        return (profile.id if profile else None, None)
    if actor.role == Role.DOCTOR.value:
        doctor = get_profile_by_user(db, actor.id)
        return (None, doctor.id if doctor else None)
    return (None, None)


def _is_party(
    appointment: Appointment, patient_id: uuid.UUID | None, doctor_id: uuid.UUID | None
) -> bool:
    return (patient_id is not None and appointment.patient_id == patient_id) or (
        doctor_id is not None and appointment.doctor_id == doctor_id
    )


def _deny(db: Session, actor: User, appointment_id: uuid.UUID, action: str) -> AppError:
    known = db.get(Appointment, appointment_id)
    audit.log(
        db,
        actor_id=actor.id,
        action=action,
        resource_type="appointment",
        resource_id=appointment_id,
        patient_id=known.patient_id if known else None,
        outcome=Outcome.DENIED,
    )
    db.commit()
    return NOT_FOUND


def _load_for_party(
    db: Session, actor: User, appointment_id: uuid.UUID, action: str
) -> Appointment:
    """The appointment, only if the actor is its patient or its doctor."""
    appointment = db.get(Appointment, appointment_id)
    patient_id, doctor_id = _party_filter(db, actor)
    if appointment is None or not _is_party(appointment, patient_id, doctor_id):
        raise _deny(db, actor, appointment_id, action)
    return appointment


def _one(db: Session, appointment_id: uuid.UUID) -> AppointmentOut:
    row = db.execute(_query().where(Appointment.id == appointment_id)).one()
    return _out(row)


def book(db: Session, patient: User, slot_id: uuid.UUID) -> AppointmentOut:
    profile = get_patient_profile(db, patient.id)
    if profile is None:
        raise AppError(409, "PROFILE_REQUIRED", "Create your profile before booking.")
    slot = db.get(AvailabilitySlot, slot_id)
    if slot is None:
        raise AppError(404, "NOT_FOUND", "Slot not found.")
    try:
        _bookable_doctor(db, slot.doctor_id)  # the doctor must still be a doctor
    except AppError:
        raise AppError(404, "NOT_FOUND", "Slot not found.") from None
    if as_utc(slot.starts_at) <= utcnow():
        raise SLOT_TAKEN
    taken = db.scalar(
        select(Appointment.id).where(
            Appointment.slot_id == slot.id,
            Appointment.status != Status.CANCELLED.value,
        )
    )
    if taken is not None:
        raise SLOT_TAKEN
    appointment = Appointment(
        patient_id=profile.id,
        doctor_id=slot.doctor_id,
        slot_id=slot.id,
        status=Status.REQUESTED.value,
        is_synthetic=patient.is_synthetic,
    )
    db.add(appointment)
    try:
        db.flush()
    except IntegrityError:
        # Someone else booked the slot between our check and our insert.
        db.rollback()
        raise SLOT_TAKEN from None
    audit.log(
        db,
        actor_id=patient.id,
        action="appointment.request",
        resource_type="appointment",
        resource_id=appointment.id,
        patient_id=profile.id,
    )
    db.commit()
    return _one(db, appointment.id)


def list_mine(
    db: Session,
    actor: User,
    *,
    status: str | None,
    limit: int,
    offset: int,
) -> list[AppointmentOut]:
    patient_id, doctor_id = _party_filter(db, actor)
    stmt = _query()
    if patient_id is not None:
        stmt = stmt.where(Appointment.patient_id == patient_id)
    elif doctor_id is not None:
        stmt = stmt.where(Appointment.doctor_id == doctor_id)
    else:
        stmt = stmt.where(Appointment.id.is_(None))  # nothing: no profile yet
    if status is not None:
        stmt = stmt.where(Appointment.status == status)
    stmt = (
        stmt.order_by(AvailabilitySlot.starts_at, Appointment.id)
        .limit(limit)
        .offset(offset)
    )
    results = [_out(row) for row in db.execute(stmt).all()]
    audit.log(
        db,
        actor_id=actor.id,
        action="appointment.list",
        resource_type="appointment",
        patient_id=patient_id,
        detail=f"count={len(results)}",
    )
    db.commit()
    return results


def read(db: Session, actor: User, appointment_id: uuid.UUID) -> AppointmentOut:
    appointment = _load_for_party(db, actor, appointment_id, "appointment.read")
    audit.log(
        db,
        actor_id=actor.id,
        action="appointment.read",
        resource_type="appointment",
        resource_id=appointment.id,
        patient_id=appointment.patient_id,
    )
    db.commit()
    return _one(db, appointment.id)


def transition(
    db: Session, actor: User, appointment_id: uuid.UUID, name: str
) -> AppointmentOut:
    rule = TRANSITIONS[name]
    appointment = _load_for_party(db, actor, appointment_id, rule.action)
    if actor.role not in rule.roles:
        # Cannot happen through the router (roles are checked there); kept as a
        # second lock so the state machine is safe on its own.
        raise _deny(db, actor, appointment_id, rule.action)
    if appointment.status not in rule.allowed_from:
        raise AppError(
            409,
            "INVALID_TRANSITION",
            f"A {appointment.status} appointment cannot be {rule.to.value}.",
        )
    slot = db.get(AvailabilitySlot, appointment.slot_id)
    assert slot is not None
    if name in ("confirm", "cancel") and as_utc(slot.starts_at) <= utcnow():
        raise AppError(
            409, "SLOT_STARTED", "This appointment time has already started."
        )
    before = appointment.status
    appointment.status = rule.to.value
    if name == "confirm":
        appointment.jitsi_url = new_jitsi_url()
    audit.log(
        db,
        actor_id=actor.id,
        action=rule.action,
        resource_type="appointment",
        resource_id=appointment.id,
        patient_id=appointment.patient_id,
        detail=f"{before}->{rule.to.value}",
    )
    db.commit()
    return _one(db, appointment.id)
