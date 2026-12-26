import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]
RoleName = Literal[
    "patient",
    "doctor",
    "clinic_admin",
    "pharmacist",
    "student",
    "lab_staff",
    "super_admin",
]


class RegisterRequest(BaseModel):
    email: Email
    password: NewPassword
    full_name: FullName
    # Public registration may only create these roles. "doctor" is for the demo:
    # registration.check_role refuses it for a real account on a hosted site.
    role: Literal["patient", "student", "doctor"]
    # Needed only while registration is by invite.
    invite_code: Annotated[str, StringConstraints(max_length=200)] | None = None


class RegistrationInfo(BaseModel):
    mode: Literal["open", "invite", "closed"]


class LoginRequest(BaseModel):
    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class RoleUpdate(BaseModel):
    role: RoleName


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: RoleName


class StatusOut(BaseModel):
    status: str
