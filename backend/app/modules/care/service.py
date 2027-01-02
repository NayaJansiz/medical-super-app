"""Doctor profiles and availability slots. No HTTP here."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import as_utc, utcnow
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.care.models import (
    Appointment,
    AppointmentStatus,
    AvailabilitySlot,
    DoctorProfile,
)
from app.modules.care.schemas import (
    DoctorListItem,
    DoctorProfileOut,
    DoctorProfileUpdate,
    SlotCreate,
    SlotOut,
)


def get_profile_by_user(db: Session, user_id: uuid.UUID) -> DoctorProfile | None:
    return db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == user_id))


def _require_profile(db: Session, doctor: User) -> DoctorProfile:
    profile = get_profile_by_user(db, doctor.id)
    if profile is None:
        raise AppError(409, "PROFILE_REQUIRED", "Create your doctor profile first.")
    return profile


def _profile_out(profile: DoctorProfile, doctor: User) -> DoctorProfileOut:
    return DoctorProfileOut(
        id=profile.id, full_name=doctor.full_name, specialty=profile.specialty
    )


def read_my_profile(db: Session, doctor: User) -> DoctorProfileOut:
    profile = get_profile_by_user(db, doctor.id)
    if profile is None:
        raise AppError(404, "NOT_FOUND", "Profile not created yet.")
    return _profile_out(profile, doctor)


def save_my_profile(
    db: Session, doctor: User, data: DoctorProfileUpdate
) -> DoctorProfileOut:
    profile = get_profile_by_user(db, doctor.id)
    action = "doctor_profile.update"
    if profile is None:
        profile = DoctorProfile(
            user_id=doctor.id,
            specialty=data.specialty,
            is_synthetic=doctor.is_synthetic,
        )
        db.add(profile)
        db.flush()
        action = "doctor_profile.create"
    else:
        profile.specialty = data.specialty
    audit.log(
        db,
        actor_id=doctor.id,
        action=action,
        resource_type="doctor_profile",
        resource_id=profile.id,
    )
    db.commit()
    db.refresh(profile)
    return _profile_out(profile, doctor)


def _bookable_doctor(db: Session, doctor_id: uuid.UUID) -> tuple[DoctorProfile, User]:
    """A doctor can be booked only while their user is currently an active doctor."""
    row = db.execute(
        select(DoctorProfile, User)
        .join(User, User.id == DoctorProfile.user_id)
        .where(
            DoctorProfile.id == doctor_id,
            User.role == Role.DOCTOR.value,
            User.is_active.is_(True),
        )
    ).first()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Doctor not found.")
    return row[0], row[1]


def list_doctors(db: Session) -> list[DoctorListItem]:
    rows = db.execute(
        select(DoctorProfile, User.full_name)
        .join(User, User.id == DoctorProfile.user_id)
        .where(User.role == Role.DOCTOR.value, User.is_active.is_(True))
        .order_by(User.full_name, DoctorProfile.id)
    ).all()
    return [
        DoctorListItem(id=profile.id, full_name=name, specialty=profile.specialty)
        for profile, name in rows
    ]


def booked_slot_ids(db: Session, slot_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    """Slots that hold an appointment in any status except cancelled."""
    if not slot_ids:
        return set()
    return set(
        db.scalars(
            select(Appointment.slot_id).where(
                Appointment.slot_id.in_(slot_ids),
                Appointment.status != AppointmentStatus.CANCELLED.value,
            )
        ).all()
    )


def _slot_out(slot: AvailabilitySlot, *, is_booked: bool = False) -> SlotOut:
    return SlotOut(
        id=slot.id,
        doctor_id=slot.doctor_id,
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
        is_booked=is_booked,
    )


def create_slot(db: Session, doctor: User, data: SlotCreate) -> SlotOut:
    profile = _require_profile(db, doctor)
    overlap = AppError(
        409, "SLOT_OVERLAP", "This time overlaps one of your other slots."
    )
    existing = db.scalars(
        select(AvailabilitySlot).where(AvailabilitySlot.doctor_id == profile.id)
    ).all()
    for other in existing:
        if (
            as_utc(other.starts_at) < data.ends_at
            and as_utc(other.ends_at) > data.starts_at
        ):
            raise overlap
    slot = AvailabilitySlot(
        doctor_id=profile.id,
        starts_at=data.starts_at,
        ends_at=data.ends_at,
        is_synthetic=doctor.is_synthetic,
    )
    db.add(slot)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise overlap from None
    audit.log(
        db,
        actor_id=doctor.id,
        action="slot.create",
        resource_type="availability_slot",
        resource_id=slot.id,
    )
    db.commit()
    db.refresh(slot)
    return _slot_out(slot)


def list_my_slots(db: Session, doctor: User, *, include_past: bool) -> list[SlotOut]:
    profile = get_profile_by_user(db, doctor.id)
    if profile is None:
        return []
    slots = db.scalars(
        select(AvailabilitySlot)
        .where(AvailabilitySlot.doctor_id == profile.id)
        .order_by(AvailabilitySlot.starts_at)
    ).all()
    now = utcnow()
    shown = [s for s in slots if include_past or as_utc(s.starts_at) > now]
    booked = booked_slot_ids(db, [s.id for s in shown])
    return [_slot_out(s, is_booked=s.id in booked) for s in shown]


def delete_slot(db: Session, doctor: User, slot_id: uuid.UUID) -> None:
    profile = get_profile_by_user(db, doctor.id)
    slot = db.get(AvailabilitySlot, slot_id)
    # Someone else's slot looks exactly like a missing one.
    if profile is None or slot is None or slot.doctor_id != profile.id:
        raise AppError(404, "NOT_FOUND", "Slot not found.")
    if (
        db.scalar(select(Appointment.id).where(Appointment.slot_id == slot.id))
        is not None
    ):
        raise AppError(
            409,
            "SLOT_HAS_APPOINTMENTS",
            "This slot has appointments and cannot be deleted.",
        )
    audit.log(
        db,
        actor_id=doctor.id,
        action="slot.delete",
        resource_type="availability_slot",
        resource_id=slot.id,
    )
    db.delete(slot)
    db.commit()


def list_open_slots(db: Session, doctor_id: uuid.UUID) -> list[SlotOut]:
    """Future slots of one bookable doctor, soonest first."""
    profile, _ = _bookable_doctor(db, doctor_id)
    slots = db.scalars(
        select(AvailabilitySlot)
        .where(AvailabilitySlot.doctor_id == profile.id)
        .order_by(AvailabilitySlot.starts_at)
    ).all()
    now = utcnow()
    future = [s for s in slots if as_utc(s.starts_at) > now]
    booked = booked_slot_ids(db, [s.id for s in future])
    return [_slot_out(s) for s in future if s.id not in booked]


def next_open_slots(
    db: Session, doctor_ids: list[uuid.UUID], limit: int
) -> list[SlotOut]:
    """The soonest free slots of these doctors together."""
    slots = db.scalars(
        select(AvailabilitySlot)
        .where(
            AvailabilitySlot.doctor_id.in_(doctor_ids),
            AvailabilitySlot.starts_at > utcnow(),
            ~select(Appointment.id)
            .where(
                Appointment.slot_id == AvailabilitySlot.id,
                Appointment.status != AppointmentStatus.CANCELLED.value,
            )
            .exists(),
        )
        .order_by(AvailabilitySlot.starts_at, AvailabilitySlot.id)
        .limit(limit)
    ).all()
    return [_slot_out(slot) for slot in slots]
