from fastapi import APIRouter

from app.modules.auth.deps import CurrentUser, DbSession
from app.modules.dashboard import service
from app.modules.dashboard.schemas import Dashboard

router = APIRouter(prefix="/api/v1")


@router.get("/dashboard", response_model=Dashboard)
def dashboard(user: CurrentUser, db: DbSession) -> Dashboard:
    """Allowed: any logged-in role. The fields depend on the caller's role."""
    return service.build(db, user)
