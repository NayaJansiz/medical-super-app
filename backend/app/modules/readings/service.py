"""Home readings: the patient writes them, a doctor with consent reads them.

A doctor reads them only through authorize_access(), or through attention(),
which covers exactly the patients whose consent is active at that moment.
"""

import uuid
from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import as_utc, utcnow
from app.modules.audit import service as audit
from app.modules.audit.models import AuditLog, Outcome
from app.modules.auth.models import User
from app.modules.readings.flags import WEIGHT_GAIN_WITHIN, flag_of, flags
from app.modules.readings.models import Kind, Reading
from app.modules.readings.schemas import (
    AttentionOut,
    PatientReadingsOut,
    ReadingCreate,
    ReadingOut,
)
from app.modules.records.models import Scope
from app.modules.records.service import (
    authorize_access,
    get_profile_by_user,
    list_received_consents,
)

SHOWN = 200
MAX_PER_DAY = 50
ATTENTION_FOR = timedelta(days=14)
ATTENTION_SHOWN = 3
# The doctor's home page reloads often. One entry an hour tells the patient
# the same and keeps their access log readable.
LOG_ATTENTION_EVERY = timedelta(hours=1)


def _out(readings: Sequence[Reading]) -> list[ReadingOut]:
    by_id = flags(readings)
    return [
        ReadingOut(
            id=r.id,
            kind=Kind(r.kind),
            value=r.value,
            diastolic=r.diastolic,
            measured_at=r.measured_at,
            flag=by_id[r.id],
        )
        for r in readings
    ]


def _latest(db: Session, patient_id: uuid.UUID) -> Sequence[Reading]:
    return db.scalars(
        select(Reading)
        .where(Reading.patient_id == patient_id)
        .order_by(Reading.measured_at.desc(), Reading.id)
        .limit(SHOWN)
    ).all()


def add(db: Session, patient: User, data: ReadingCreate) -> ReadingOut:
    profile = get_profile_by_user(db, patient.id)
    if profile is None:
        raise AppError(409, "PROFILE_REQUIRED", "Create your profile first.")
    today = db.scalar(
        select(func.count())
        .select_from(Reading)
        .where(
            Reading.patient_id == profile.id,
            Reading.created_at > utcnow() - timedelta(days=1),
        )
    )
    if (today or 0) >= MAX_PER_DAY:
        raise AppError(429, "RATE_LIMITED", "Too many readings in one day.")
    reading = Reading(
        patient_id=profile.id,
        kind=data.kind.value,
        value=data.value,
        diastolic=data.diastolic,
        measured_at=data.measured_at,
        is_synthetic=patient.is_synthetic,
    )
    db.add(reading)
    db.flush()
    _log(db, patient, profile.id, "reading.create", reading.id)
    db.commit()
    db.refresh(reading)
    earlier = db.scalars(
        select(Reading).where(
            Reading.patient_id == profile.id,
            Reading.measured_at >= data.measured_at - WEIGHT_GAIN_WITHIN,
        )
    ).all()
    return ReadingOut(
        id=reading.id,
        kind=data.kind,
        value=reading.value,
        diastolic=reading.diastolic,
        measured_at=reading.measured_at,
        flag=flag_of(reading, earlier),
    )


def remove(db: Session, patient: User, reading_id: uuid.UUID) -> None:
    profile = get_profile_by_user(db, patient.id)
    reading = db.get(Reading, reading_id)
    # Someone else's reading looks exactly like a missing one.
    if profile is None or reading is None or reading.patient_id != profile.id:
        raise AppError(404, "NOT_FOUND", "Reading not found.")
    db.delete(reading)
    _log(db, patient, profile.id, "reading.delete", reading_id)
    db.commit()


def list_own(db: Session, patient: User) -> list[ReadingOut]:
    profile = get_profile_by_user(db, patient.id)
    return [] if profile is None else _out(_latest(db, profile.id))


def read(db: Session, actor: User, patient_id: uuid.UUID) -> PatientReadingsOut:
    profile = authorize_access(db, actor, patient_id, Scope.READ, "reading.read")
    _log(db, actor, profile.id, "reading.read")
    db.commit()  # the audit row is saved before any data is returned
    owner = db.get_one(User, profile.user_id)
    return PatientReadingsOut(
        patient_name=owner.full_name, readings=_out(_latest(db, profile.id))
    )


def attention(db: Session, doctor: User) -> list[AttentionOut]:
    """Patients who share with this doctor and had a flagged reading lately."""
    # One patient can give both a read and an edit consent.
    names = {c.patient_id: c.patient_name for c in list_received_consents(db, doctor)}
    since = utcnow() - ATTENTION_FOR
    rows = db.scalars(
        select(Reading)
        .where(
            Reading.patient_id.in_(names),
            # A little further back, to compare the first weights with.
            Reading.measured_at >= since - WEIGHT_GAIN_WITHIN,
        )
        .order_by(Reading.measured_at.desc(), Reading.id)
    ).all()
    by_patient: dict[uuid.UUID, list[Reading]] = {}
    for row in rows:
        by_patient.setdefault(row.patient_id, []).append(row)

    result = []
    for patient_id, readings in by_patient.items():
        flagged = [
            r for r in _out(readings) if r.flag and as_utc(r.measured_at) >= since
        ]
        if flagged:
            result.append(
                AttentionOut(
                    patient_id=patient_id,
                    patient_name=names[patient_id],
                    readings=flagged[:ATTENTION_SHOWN],
                )
            )
            _log_attention(db, doctor, patient_id)
    db.commit()  # the audit rows are saved before any data is returned
    result.sort(key=lambda item: item.readings[0].measured_at, reverse=True)
    return result


def _log_attention(db: Session, doctor: User, patient_id: uuid.UUID) -> None:
    logged = db.scalar(
        select(AuditLog.id)
        .where(
            AuditLog.actor_id == doctor.id,
            AuditLog.patient_id == patient_id,
            AuditLog.action == "reading.attention",
            AuditLog.outcome == Outcome.SUCCESS.value,
            AuditLog.at > utcnow() - LOG_ATTENTION_EVERY,
        )
        .limit(1)
    )
    if logged is None:
        _log(db, doctor, patient_id, "reading.attention")


def _log(
    db: Session,
    actor: User,
    patient_id: uuid.UUID,
    action: str,
    reading_id: uuid.UUID | None = None,
) -> None:
    audit.log(
        db,
        actor_id=actor.id,
        action=action,
        resource_type="reading",
        resource_id=reading_id,
        patient_id=patient_id,
    )
