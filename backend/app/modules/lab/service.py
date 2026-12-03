"""Lab tests, reference ranges and results.

Rules (see DECISIONS.md, 2026-12-03):
- The flag is computed on the server from the reference range that matches the
  patient's sex and age. The client never sends a flag.
- A result is saved unconfirmed. Patients and doctors only ever see confirmed
  results. Everything is labelled unverified until confirmed, and while the
  range itself is unverified.
- Reading a patient's results goes through authorize_access() (owner, or a
  doctor with an active records:read consent) and is audited.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import utcnow
from app.modules.audit import service as audit
from app.modules.audit.models import Outcome
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.auth.service import get_user_by_email
from app.modules.lab.models import LabResult, LabTest, ReferenceRange
from app.modules.lab.schemas import (
    LabResultCreate,
    LabResultOut,
    LabTestOut,
    RangeOut,
    TestRef,
)
from app.modules.records.models import PatientProfile, Scope
from app.modules.records.service import authorize_access, get_profile_by_user

RESULT_LIMIT = 200


def compute_flag(
    value: float,
    low: float | None,
    high: float | None,
    critical_low: float | None = None,
    critical_high: float | None = None,
) -> str:
    """Boundaries: value equal to low or high is normal; equal to a critical
    bound is critical."""
    if low is None or high is None:
        return "unknown"
    if critical_low is not None and value <= critical_low:
        return "critical_low"
    if critical_high is not None and value >= critical_high:
        return "critical_high"
    if value < low:
        return "low"
    if value > high:
        return "high"
    return "normal"


def select_range(
    ranges: list[ReferenceRange], sex: str, age_years: int
) -> ReferenceRange | None:
    """Prefer a sex-specific band over 'any', then the narrowest age band."""
    fits = [
        r
        for r in ranges
        if r.sex in (sex, "any") and r.age_min_years <= age_years <= r.age_max_years
    ]
    if not fits:
        return None
    fits.sort(
        key=lambda r: (
            0 if r.sex == sex else 1,
            r.age_max_years - r.age_min_years,
            str(r.id),
        )
    )
    return fits[0]


def list_tests(db: Session) -> list[LabTestOut]:
    tests = db.scalars(select(LabTest).order_by(LabTest.name)).all()
    ranges = db.scalars(select(ReferenceRange)).all()
    out: list[LabTestOut] = []
    for test in tests:
        mine = sorted(
            (r for r in ranges if r.test_id == test.id),
            key=lambda r: (r.sex, r.age_min_years),
        )
        out.append(
            LabTestOut(
                id=test.id,
                code=test.code,
                name=test.name,
                unit=test.unit,
                source=test.source,
                verification_status=test.verification_status,
                ranges=[
                    RangeOut(
                        sex=r.sex,
                        age_min_years=r.age_min_years,
                        age_max_years=r.age_max_years,
                        low=r.low,
                        high=r.high,
                        critical_low=r.critical_low,
                        critical_high=r.critical_high,
                        source=r.source,
                        verification_status=r.verification_status,
                    )
                    for r in mine
                ],
            )
        )
    return out


def _to_out(result: LabResult, test: LabTest) -> LabResultOut:
    return LabResultOut(
        id=result.id,
        patient_id=result.patient_id,
        test=TestRef(id=test.id, code=test.code, name=test.name, unit=test.unit),
        value=result.value,
        unit=test.unit,
        flag=result.flag,  # type: ignore[arg-type]
        reference_low=result.reference_low,
        reference_high=result.reference_high,
        taken_at=result.taken_at,
        confirmed=result.confirmed,
        confirmed_at=result.confirmed_at,
        unverified=(not result.confirmed) or result.range_verification != "verified",
        is_synthetic=result.is_synthetic,
    )


def _find_patient(db: Session, actor: User, email: str) -> PatientProfile:
    user = get_user_by_email(db, email)
    profile = (
        get_profile_by_user(db, user.id)
        if user is not None and user.role == Role.PATIENT.value
        else None
    )
    if user is None or profile is None:
        audit.log(
            db,
            actor_id=actor.id,
            action="lab.result.create",
            resource_type="lab_result",
            outcome=Outcome.DENIED,
            detail="patient not found",
        )
        db.commit()
        raise AppError(404, "NOT_FOUND", "Patient not found.")
    return profile


def create_result(db: Session, actor: User, data: LabResultCreate) -> LabResultOut:
    profile = _find_patient(db, actor, str(data.patient_email))
    test = db.get(LabTest, data.test_id)
    if test is None:
        raise AppError(404, "NOT_FOUND", "Lab test not found.")
    ranges = list(
        db.scalars(select(ReferenceRange).where(ReferenceRange.test_id == test.id))
    )
    chosen = select_range(ranges, data.sex, data.age_years)
    flag = (
        compute_flag(
            data.value,
            chosen.low,
            chosen.high,
            chosen.critical_low,
            chosen.critical_high,
        )
        if chosen
        else "unknown"
    )
    result = LabResult(
        id=uuid.uuid4(),
        patient_id=profile.id,
        test_id=test.id,
        value=data.value,
        sex=data.sex,
        age_years=data.age_years,
        taken_at=data.taken_at,
        flag=flag,
        reference_low=chosen.low if chosen else None,
        reference_high=chosen.high if chosen else None,
        range_source=chosen.source if chosen else None,
        range_verification=chosen.verification_status if chosen else "unverified",
        entered_by=actor.id,
        is_synthetic=bool(test.is_synthetic),
    )
    db.add(result)
    audit.log(
        db,
        actor_id=actor.id,
        action="lab.result.create",
        resource_type="lab_result",
        resource_id=result.id,
        patient_id=profile.id,
        detail=test.code,
    )
    db.commit()
    db.refresh(result)
    return _to_out(result, test)


def confirm_result(db: Session, actor: User, result_id: uuid.UUID) -> LabResultOut:
    result = db.get(LabResult, result_id)
    if result is None:
        raise AppError(404, "NOT_FOUND", "Lab result not found.")
    if result.confirmed:
        raise AppError(409, "ALREADY_CONFIRMED", "This result is already confirmed.")
    test = db.get(LabTest, result.test_id)
    assert test is not None
    result.confirmed = True
    result.confirmed_by = actor.id
    result.confirmed_at = utcnow()
    audit.log(
        db,
        actor_id=actor.id,
        action="lab.result.confirm",
        resource_type="lab_result",
        resource_id=result.id,
        patient_id=result.patient_id,
        detail=test.code,
    )
    db.commit()
    db.refresh(result)
    return _to_out(result, test)


def list_entered(db: Session, actor: User) -> list[LabResultOut]:
    rows = db.execute(
        select(LabResult, LabTest)
        .join(LabTest, LabTest.id == LabResult.test_id)
        .where(LabResult.entered_by == actor.id)
        .order_by(LabResult.created_at.desc())
        .limit(RESULT_LIMIT)
    ).all()
    audit.log(
        db,
        actor_id=actor.id,
        action="lab.result.list_entered",
        resource_type="lab_result",
    )
    db.commit()
    return [_to_out(result, test) for result, test in rows]


def list_for_patient(
    db: Session, actor: User, patient_id: uuid.UUID
) -> list[LabResultOut]:
    profile = authorize_access(db, actor, patient_id, Scope.READ, "lab.read")
    rows = db.execute(
        select(LabResult, LabTest)
        .join(LabTest, LabTest.id == LabResult.test_id)
        .where(LabResult.patient_id == profile.id, LabResult.confirmed.is_(True))
        .order_by(LabResult.taken_at.desc())
        .limit(RESULT_LIMIT)
    ).all()
    audit.log(
        db,
        actor_id=actor.id,
        action="lab.read",
        resource_type="lab_result",
        patient_id=profile.id,
    )
    db.commit()  # the audit row is saved before any data is returned
    return [_to_out(result, test) for result, test in rows]


def list_mine(db: Session, patient: User) -> list[LabResultOut]:
    profile = get_profile_by_user(db, patient.id)
    if profile is None:
        return []
    return list_for_patient(db, patient, profile.id)
