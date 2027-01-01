"""The patient's choice to let the assistant use their own record.

Off until the patient turns it on. The provider then gets the record without the
name, only with questions that are answered, and each time is in the access log.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.assistant.models import AssistantRecordAccess
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.readings.models import Kind, Reading
from app.modules.records.models import PatientProfile
from app.modules.records.service import get_profile_by_user

MAX_FIELD_CHARS = 1000
READINGS_EACH = 3
_UNITS = {
    Kind.BLOOD_PRESSURE: ("Blood pressure", "mmHg"),
    Kind.BLOOD_SUGAR: ("Blood sugar", "mg/dL"),
    Kind.WEIGHT: ("Weight", "kg"),
}


def _log(db: Session, user_id: uuid.UUID, profile_id: uuid.UUID, action: str) -> None:
    audit.log(
        db,
        actor_id=user_id,
        action=action,
        resource_type="patient_profile",
        resource_id=profile_id,
        patient_id=profile_id,
    )


def is_allowed(db: Session, user_id: uuid.UUID) -> bool:
    profile = get_profile_by_user(db, user_id)
    return profile is not None and db.get(AssistantRecordAccess, profile.id) is not None


def set_allowed(db: Session, patient: User, allowed: bool) -> None:
    """Choosing the same again changes nothing."""
    profile = get_profile_by_user(db, patient.id)
    if profile is None:
        if not allowed:
            return
        raise AppError(
            409, "PROFILE_REQUIRED", "Create your profile before the assistant uses it."
        )
    access = db.get(AssistantRecordAccess, profile.id)
    if allowed == (access is not None):
        return
    if access is None:
        db.add(AssistantRecordAccess(patient_id=profile.id))
        _log(db, patient.id, profile.id, "assistant.allow_record")
    else:
        db.delete(access)
        _log(db, patient.id, profile.id, "assistant.stop_record")
    db.commit()


def read(db: Session, user_id: uuid.UUID) -> str:
    """The user's own record as text. Empty when it is off or has nothing."""
    if not is_allowed(db, user_id):
        return ""
    profile = get_profile_by_user(db, user_id)
    assert profile is not None
    lines = _profile_lines(profile) + _reading_lines(db, profile.id)
    if lines:
        _log(db, user_id, profile.id, "assistant.read_record")
        db.commit()  # the audit row is saved before the record leaves the app
    return "\n".join(lines)


def _profile_lines(profile: PatientProfile) -> list[str]:
    fields = {
        "Allergies": profile.allergies,
        "Medicines": profile.medication_history,
        "Conditions": profile.medical_history,
        "Surgeries": profile.surgeries,
    }
    return [
        f"{name}: {' '.join(text.split())[:MAX_FIELD_CHARS]}"
        for name, text in fields.items()
        if text and text.strip()
    ]


def _reading_lines(db: Session, patient_id: uuid.UUID) -> list[str]:
    lines = []
    for kind, (name, unit) in _UNITS.items():
        latest = db.scalars(
            select(Reading)
            .where(Reading.patient_id == patient_id, Reading.kind == kind.value)
            .order_by(Reading.measured_at.desc())
            .limit(READINGS_EACH)
        ).all()
        values = [
            f"{r.value:g}" + (f"/{r.diastolic:g}" if r.diastolic is not None else "")
            for r in latest
        ]
        if values:
            lines.append(f"{name} at home, newest first: {', '.join(values)} {unit}")
    return lines
