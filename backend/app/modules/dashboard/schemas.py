from pydantic import BaseModel


class PatientDashboard(BaseModel):
    upcoming_appointments: int
    unpaid_invoices: int
    active_consents: int
    confirmed_lab_results: int


class DoctorDashboard(BaseModel):
    requested: int
    upcoming_confirmed: int
    unpaid_invoices_issued: int
    patients_with_consent: int


class PharmacistDashboard(BaseModel):
    drugs: int
    unverified_drugs: int


class LabDashboard(BaseModel):
    awaiting_confirmation: int


class StudentDashboard(BaseModel):
    attempts: int
    # Mean percentage (0-100) of submitted attempts; null before the first one.
    average_score: float | None


class AdminDashboard(BaseModel):
    users_by_role: dict[str, int]
    audit_rows_24h: int


class EmptyDashboard(BaseModel):
    """Roles with no counts yet (clinic_admin, until clinic scoping exists)."""


Dashboard = (
    PatientDashboard
    | DoctorDashboard
    | PharmacistDashboard
    | LabDashboard
    | StudentDashboard
    | AdminDashboard
    | EmptyDashboard
)
