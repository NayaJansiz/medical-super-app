import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile

from app.modules.auth.deps import DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.pharmacy import csv_import, service
from app.modules.pharmacy.schemas import (
    DrugOut,
    ImportResult,
    InteractionRequest,
    InteractionResult,
)

router = APIRouter(prefix="/api/v1")

Reader = Annotated[
    User,
    Depends(
        require_roles(Role.PATIENT, Role.DOCTOR, Role.PHARMACIST, Role.SUPER_ADMIN)
    ),
]


@router.get("/drugs", response_model=list[DrugOut])
def search_drugs(
    user: Reader,
    db: DbSession,
    q: Annotated[str, Query(min_length=2, max_length=100)],
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[DrugOut]:
    """Allowed: patient, doctor, pharmacist, super_admin. Brand or ingredient."""
    return service.search(db, q, limit=limit, offset=offset)


@router.get("/drugs/{drug_id}", response_model=DrugOut)
def read_drug(drug_id: uuid.UUID, user: Reader, db: DbSession) -> DrugOut:
    """Allowed: patient, doctor, pharmacist, super_admin. Doses only if verified."""
    return service.read(db, drug_id)


@router.get("/drugs/{drug_id}/alternatives", response_model=list[DrugOut])
def drug_alternatives(drug_id: uuid.UUID, user: Reader, db: DbSession) -> list[DrugOut]:
    """Allowed: patient, doctor, pharmacist, super_admin. Same ingredient, strength."""
    return service.alternatives(db, drug_id)


@router.post("/interactions/check", response_model=InteractionResult)
def check_interactions(
    payload: InteractionRequest, user: Reader, db: DbSession
) -> InteractionResult:
    """Allowed: patient, doctor, pharmacist, super_admin. 2 to 10 different drugs."""
    return service.check_interactions(db, payload.drug_ids)


Importer = Annotated[User, Depends(require_roles(Role.PHARMACIST, Role.SUPER_ADMIN))]


@router.post("/admin/drugs/import", response_model=ImportResult)
def import_drugs(
    file: UploadFile, user: Importer, db: DbSession, dry_run: bool = True
) -> ImportResult:
    """Allowed: pharmacist, super_admin. CSV, 2 MB and 1000 rows at most.
    Nothing is saved unless dry_run=false. Imported drugs are unverified."""
    content = file.file.read(csv_import.MAX_BYTES + 1)
    return csv_import.import_drugs(db, user, content, dry_run=dry_run)
