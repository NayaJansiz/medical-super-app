import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.deps import DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.cards import service
from app.modules.cards.schemas import (
    CardOpen,
    CardShareCreate,
    CardShareOut,
    NewCardShareOut,
    SharedCardOut,
)

router = APIRouter(prefix="/api/v1")

PatientOnly = Annotated[User, Depends(require_roles(Role.PATIENT))]


@router.post("/card-shares", response_model=NewCardShareOut, status_code=201)
def create_code(
    payload: CardShareCreate, patient: PatientOnly, db: DbSession
) -> NewCardShareOut:
    """Allowed: patient, for their own card. The code is in this answer only."""
    return service.create(db, patient, payload.hours)


@router.get("/card-shares", response_model=list[CardShareOut])
def my_codes(patient: PatientOnly, db: DbSession) -> list[CardShareOut]:
    """Allowed: patient. My codes that still work, without the codes themselves."""
    return service.list_active(db, patient)


@router.post("/card-shares/{share_id}/revoke", status_code=204)
def cancel_code(share_id: uuid.UUID, patient: PatientOnly, db: DbSession) -> None:
    """Allowed: the patient who made the code."""
    service.revoke(db, patient, share_id)


@router.post("/card-shares/open", response_model=SharedCardOut)
def open_shared_card(payload: CardOpen, db: DbSession) -> SharedCardOut:
    """Allowed: anyone holding a working code. Every opening is logged.

    The code is sent in the body, so it is never part of an address that a
    server or proxy could keep in its logs.
    """
    return service.open_card(db, payload.token)
