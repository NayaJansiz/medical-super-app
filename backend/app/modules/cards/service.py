"""Sharing the health card by code (the QR code holds a link with the code).

Whoever holds a working code can read the card without an account, so:
- the code is random (256 bits), shown once, and stored only as a hash
- it opens the card and nothing else, until it ends or the patient cancels it
- every opening is in the patient's access log, saved before the card is sent
- a wrong, ended and cancelled code all give the same answer
"""

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_token, new_session_token
from app.core.timeutil import as_utc, utcnow
from app.modules.audit import service as audit
from app.modules.audit.models import AuditLog, Outcome
from app.modules.auth.models import User
from app.modules.cards.models import CardShare
from app.modules.cards.schemas import (
    CardShareOut,
    CardVisit,
    NewCardShareOut,
    SharedCardOut,
)
from app.modules.care.models import (
    Appointment,
    AppointmentStatus,
    AvailabilitySlot,
    DoctorProfile,
)
from app.modules.records.models import PatientProfile
from app.modules.records.service import get_profile_by_user

MAX_ACTIVE_CODES = 5
# The access log can never be emptied, so one code must not be able to flood it.
MAX_OPENINGS_PER_HOUR = 60
VISITS_SHOWN = 5

NOT_WORKING = AppError(404, "NOT_FOUND", "This code does not work.")


def _active(db: Session, patient_id: uuid.UUID) -> list[CardShare]:
    return list(
        db.scalars(
            select(CardShare)
            .where(
                CardShare.patient_id == patient_id,
                CardShare.revoked_at.is_(None),
                CardShare.expires_at > utcnow(),
            )
            .order_by(CardShare.created_at.desc(), CardShare.id)
        ).all()
    )


def create(db: Session, patient: User, hours: int) -> NewCardShareOut:
    profile = get_profile_by_user(db, patient.id)
    if profile is None:
        raise AppError(
            409, "PROFILE_REQUIRED", "Create your profile before sharing it."
        )
    if len(_active(db, profile.id)) >= MAX_ACTIVE_CODES:
        raise AppError(
            409, "TOO_MANY_CODES", "Cancel one of your codes before making another."
        )
    token = new_session_token()
    share = CardShare(
        patient_id=profile.id,
        token_hash=hash_token(token),
        expires_at=utcnow() + timedelta(hours=hours),
        is_synthetic=patient.is_synthetic,
    )
    db.add(share)
    db.flush()
    audit.log(
        db,
        actor_id=patient.id,
        action="card_share.create",
        resource_type="card_share",
        resource_id=share.id,
        patient_id=profile.id,
        detail=f"hours={hours}",
    )
    db.commit()
    db.refresh(share)
    return NewCardShareOut(
        id=share.id,
        created_at=share.created_at,
        expires_at=share.expires_at,
        token=token,
    )


def list_active(db: Session, patient: User) -> list[CardShareOut]:
    profile = get_profile_by_user(db, patient.id)
    if profile is None:
        return []
    return [
        CardShareOut(id=s.id, created_at=s.created_at, expires_at=s.expires_at)
        for s in _active(db, profile.id)
    ]


def revoke(db: Session, patient: User, share_id: uuid.UUID) -> None:
    """Cancelling twice is fine: the code does not work either way."""
    profile = get_profile_by_user(db, patient.id)
    share = db.get(CardShare, share_id)
    # Someone else's code looks exactly like a missing one.
    if profile is None or share is None or share.patient_id != profile.id:
        raise AppError(404, "NOT_FOUND", "Code not found.")
    if share.revoked_at is not None:
        return
    share.revoked_at = utcnow()
    audit.log(
        db,
        actor_id=patient.id,
        action="card_share.revoke",
        resource_type="card_share",
        resource_id=share.id,
        patient_id=profile.id,
    )
    db.commit()


def open_card(db: Session, token: str) -> SharedCardOut:
    share = db.scalar(
        select(CardShare).where(CardShare.token_hash == hash_token(token))
    )
    if share is None:
        raise NOT_WORKING
    _check_rate(db, share)
    profile = db.get_one(PatientProfile, share.patient_id)
    owner = db.get_one(User, profile.user_id)
    works = (
        share.revoked_at is None
        and as_utc(share.expires_at) > utcnow()
        and owner.is_active
    )
    audit.log(
        db,
        # Nobody is signed in. The code stands in for the person who holds it.
        actor_id=share.id,
        action="card.open",
        resource_type="card_share",
        resource_id=share.id,
        patient_id=profile.id,
        outcome=Outcome.SUCCESS if works else Outcome.DENIED,
    )
    db.commit()  # the audit row is saved before any data is returned
    if not works:
        raise NOT_WORKING
    return SharedCardOut(
        full_name=owner.full_name,
        allergies=profile.allergies,
        medical_history=profile.medical_history,
        medication_history=profile.medication_history,
        surgeries=profile.surgeries,
        updated_at=profile.updated_at,
        visits=_latest_visits(db, profile.id),
        expires_at=share.expires_at,
    )


def _check_rate(db: Session, share: CardShare) -> None:
    openings = db.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.patient_id == share.patient_id,
            AuditLog.actor_id == share.id,
            AuditLog.at > utcnow() - timedelta(hours=1),
        )
    )
    if (openings or 0) >= MAX_OPENINGS_PER_HOUR:
        raise AppError(
            429, "RATE_LIMITED", "This code was opened too often. Try again later."
        )


def _latest_visits(db: Session, patient_id: uuid.UUID) -> list[CardVisit]:
    rows = db.execute(
        select(AvailabilitySlot.starts_at, User.full_name, DoctorProfile.specialty)
        .select_from(Appointment)
        .join(AvailabilitySlot, AvailabilitySlot.id == Appointment.slot_id)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_id)
        .join(User, User.id == DoctorProfile.user_id)
        .where(
            Appointment.patient_id == patient_id,
            Appointment.status == AppointmentStatus.COMPLETED.value,
        )
        .order_by(AvailabilitySlot.starts_at.desc(), Appointment.id)
        .limit(VISITS_SHOWN)
    ).all()
    return [
        CardVisit(starts_at=starts_at, doctor_name=name, specialty=specialty)
        for starts_at, name, specialty in rows
    ]
