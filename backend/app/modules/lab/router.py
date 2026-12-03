import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.deps import DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.lab import service
from app.modules.lab.schemas import LabResultCreate, LabResultOut, LabTestOut

router = APIRouter(prefix="/api/v1")

CatalogueReader = Annotated[
    User,
    Depends(require_roles(Role.PATIENT, Role.DOCTOR, Role.LAB_STAFF, Role.SUPER_ADMIN)),
]
LabStaff = Annotated[User, Depends(require_roles(Role.LAB_STAFF))]
Confirmer = Annotated[User, Depends(require_roles(Role.LAB_STAFF, Role.SUPER_ADMIN))]
PatientOnly = Annotated[User, Depends(require_roles(Role.PATIENT))]
PatientOrDoctor = Annotated[User, Depends(require_roles(Role.PATIENT, Role.DOCTOR))]


@router.get("/lab/tests", response_model=list[LabTestOut])
def lab_tests(user: CatalogueReader, db: DbSession) -> list[LabTestOut]:
    """Allowed: patient, doctor, lab_staff, super_admin. Tests with their ranges."""
    return service.list_tests(db)


@router.post("/lab/results", response_model=LabResultOut, status_code=201)
def enter_result(
    payload: LabResultCreate, staff: LabStaff, db: DbSession
) -> LabResultOut:
    """Allowed: lab_staff. Saved unconfirmed; the flag is computed here."""
    return service.create_result(db, staff, payload)


@router.get("/lab/results/entered", response_model=list[LabResultOut])
def entered_results(staff: LabStaff, db: DbSession) -> list[LabResultOut]:
    """Allowed: lab_staff. Results I entered, confirmed or not."""
    return service.list_entered(db, staff)


@router.post("/lab/results/{result_id}/confirm", response_model=LabResultOut)
def confirm_result(
    result_id: uuid.UUID, staff: Confirmer, db: DbSession
) -> LabResultOut:
    """Allowed: lab_staff, super_admin. Makes the result visible to the patient."""
    return service.confirm_result(db, staff, result_id)


@router.get("/patients/me/lab-results", response_model=list[LabResultOut])
def my_lab_results(patient: PatientOnly, db: DbSession) -> list[LabResultOut]:
    """Allowed: patient (own results, confirmed only)."""
    return service.list_mine(db, patient)


@router.get("/patients/{patient_id}/lab-results", response_model=list[LabResultOut])
def patient_lab_results(
    patient_id: uuid.UUID, user: PatientOrDoctor, db: DbSession
) -> list[LabResultOut]:
    """Allowed: the owner, or a doctor with an active records:read consent.
    Confirmed results only. Audited."""
    return service.list_for_patient(db, user, patient_id)
