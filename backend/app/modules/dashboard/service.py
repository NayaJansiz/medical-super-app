"""Counts for the home page. No HTTP here.

Every query is filtered by the caller's own id (except the pharmacy catalogue
and the super_admin totals), and only numbers leave this module.
"""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.modules.audit.models import AuditLog
from app.modules.auth.models import User
from app.modules.auth.roles import ALL_ROLES, Role
from app.modules.billing.models import Invoice, InvoiceStatus
from app.modules.care.models import (
    Appointment,
    AppointmentStatus,
    AvailabilitySlot,
    DoctorProfile,
)
from app.modules.dashboard.schemas import (
    AdminDashboard,
    Dashboard,
    DoctorDashboard,
    EmptyDashboard,
    LabDashboard,
    PatientDashboard,
    PharmacistDashboard,
    StudentDashboard,
)
from app.modules.education.models import QuizAttempt
from app.modules.lab.models import LabResult
from app.modules.pharmacy.models import Drug, Verification
from app.modules.records.models import Consent, PatientProfile


def _count(db: Session, model: Any, *where: Any) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where)) or 0


def _upcoming(db: Session, *where: Any) -> int:
    stmt = (
        select(func.count())
        .select_from(Appointment)
        .join(AvailabilitySlot, AvailabilitySlot.id == Appointment.slot_id)
        .where(AvailabilitySlot.starts_at > utcnow(), *where)
    )
    return db.scalar(stmt) or 0


def _active_consent() -> tuple[Any, Any]:
    return Consent.revoked_at.is_(None), Consent.expires_at > utcnow()


def _patient(db: Session, user_id: uuid.UUID) -> PatientDashboard:
    # A patient without a profile has a null id here, which matches no row.
    own = db.scalar(select(PatientProfile.id).where(PatientProfile.user_id == user_id))
    active = (AppointmentStatus.REQUESTED.value, AppointmentStatus.CONFIRMED.value)
    return PatientDashboard(
        upcoming_appointments=_upcoming(
            db, Appointment.patient_id == own, Appointment.status.in_(active)
        ),
        unpaid_invoices=_count(
            db,
            Invoice,
            Invoice.patient_id == own,
            Invoice.status == InvoiceStatus.ISSUED.value,
        ),
        active_consents=_count(
            db, Consent, Consent.patient_id == own, *_active_consent()
        ),
        confirmed_lab_results=_count(
            db, LabResult, LabResult.patient_id == own, LabResult.confirmed.is_(True)
        ),
    )


def _doctor(db: Session, user_id: uuid.UUID) -> DoctorDashboard:
    own = db.scalar(select(DoctorProfile.id).where(DoctorProfile.user_id == user_id))
    patients = db.scalar(
        select(func.count(func.distinct(Consent.patient_id))).where(
            Consent.grantee_user_id == user_id, *_active_consent()
        )
    )
    return DoctorDashboard(
        requested=_count(
            db,
            Appointment,
            Appointment.doctor_id == own,
            Appointment.status == AppointmentStatus.REQUESTED.value,
        ),
        upcoming_confirmed=_upcoming(
            db,
            Appointment.doctor_id == own,
            Appointment.status == AppointmentStatus.CONFIRMED.value,
        ),
        unpaid_invoices_issued=_count(
            db,
            Invoice,
            Invoice.doctor_id == own,
            Invoice.status == InvoiceStatus.ISSUED.value,
        ),
        patients_with_consent=patients or 0,
    )


def _student(db: Session, user_id: uuid.UUID) -> StudentDashboard:
    attempts = db.scalars(
        select(QuizAttempt).where(QuizAttempt.user_id == user_id)
    ).all()
    percentages = [
        100 * a.score / len(a.question_ids)
        for a in attempts
        if a.score is not None and a.question_ids
    ]
    average = round(sum(percentages) / len(percentages), 1) if percentages else None
    return StudentDashboard(attempts=len(attempts), average_score=average)


def _admin(db: Session) -> AdminDashboard:
    rows = db.execute(select(User.role, func.count()).group_by(User.role)).all()
    by_role = dict.fromkeys(ALL_ROLES, 0) | {role: total for role, total in rows}
    since = utcnow() - timedelta(hours=24)
    return AdminDashboard(
        users_by_role=by_role,
        audit_rows_24h=_count(db, AuditLog, AuditLog.at >= since),
    )


def build(db: Session, user: User) -> Dashboard:
    if user.role == Role.PATIENT.value:
        return _patient(db, user.id)
    if user.role == Role.DOCTOR.value:
        return _doctor(db, user.id)
    if user.role == Role.PHARMACIST.value:
        unverified = Drug.verification_status == Verification.UNVERIFIED.value
        return PharmacistDashboard(
            drugs=_count(db, Drug), unverified_drugs=_count(db, Drug, unverified)
        )
    if user.role == Role.LAB_STAFF.value:
        return LabDashboard(
            awaiting_confirmation=_count(
                db,
                LabResult,
                LabResult.entered_by == user.id,
                LabResult.confirmed.is_(False),
            )
        )
    if user.role == Role.STUDENT.value:
        return _student(db, user.id)
    if user.role == Role.SUPER_ADMIN.value:
        return _admin(db)
    return EmptyDashboard()
