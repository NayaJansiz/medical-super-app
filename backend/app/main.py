from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.core.config import running_commit
from app.core.errors import install_error_handlers
from app.core.hardening import install_hardening
from app.core.observability import install_observability
from app.core.readiness import readiness_problem
from app.core.static import install_static
from app.modules.assistant.router import router as assistant_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.billing.router import router as billing_router
from app.modules.cards.router import router as cards_router
from app.modules.care.appointments_router import router as appointments_router
from app.modules.care.router import router as care_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.education.router import router as education_router
from app.modules.lab.router import router as lab_router
from app.modules.pharmacy.router import router as pharmacy_router
from app.modules.readings.router import router as readings_router
from app.modules.records.router import router as records_router

app = FastAPI(title="Medical Records API", version="0.1.0")
install_error_handlers(app)
install_hardening(app)
install_observability(app)
app.include_router(auth_router)
app.include_router(records_router)
app.include_router(readings_router)
app.include_router(cards_router)
app.include_router(billing_router)
app.include_router(care_router)
app.include_router(pharmacy_router)
app.include_router(lab_router)
app.include_router(education_router)
app.include_router(appointments_router)
app.include_router(audit_router)
app.include_router(assistant_router)
app.include_router(dashboard_router)


class StatusResponse(BaseModel):
    status: str


class HealthResponse(StatusResponse):
    # Which version is live, so a deploy can be checked. The repo is public.
    commit: str | None


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """The process is alive. Must never touch the database: the host calls this
    every few seconds, and that would stop the free database from sleeping."""
    return HealthResponse(status="ok", commit=running_commit())


@app.get("/ready", response_model=StatusResponse)
def ready() -> StatusResponse:
    problem = readiness_problem()
    if problem is not None:
        raise HTTPException(status_code=503, detail=problem)
    return StatusResponse(status="ready")


# Last, so the catch-all page route never hides a real route.
install_static(app)
