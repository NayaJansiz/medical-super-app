export type Role =
  | "patient"
  | "doctor"
  | "clinic_admin"
  | "pharmacist"
  | "student"
  | "lab_staff"
  | "super_admin";

export type RegisterRole = "patient" | "student";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
}

export interface RegisterBody {
  email: string;
  password: string;
  full_name: string;
  role: RegisterRole;
  invite_code?: string;
}

export type RegistrationMode = "open" | "invite" | "closed";

export interface LoginBody {
  email: string;
  password: string;
}

export interface ProfileBody {
  allergies: string | null;
  surgeries: string | null;
  medical_history: string | null;
  medication_history: string | null;
}

export type ConsentScope = "records:read" | "records:write";

export interface GrantConsentBody {
  grantee_email: string;
  scope: ConsentScope;
  expires_at: string;
}

export interface Consent {
  id: string;
  grantee_name: string | null;
  scope: ConsentScope;
  expires_at: string;
  status: "active" | "expired" | "revoked";
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: unknown;
  };
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(
    status: number,
    code: string,
    message: string,
    details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}
