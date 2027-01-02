import type { components } from "./schema";

// Names for the generated types. Never describe an API shape by hand here:
// change the backend, then run `make api-types`.
type Schemas = components["schemas"];

export type User = Schemas["UserOut"];
export type Role = User["role"];
export type RegisterBody = Schemas["RegisterRequest"];
export type RegisterRole = RegisterBody["role"];
export type RegistrationMode = Schemas["RegistrationInfo"]["mode"];
export type LoginBody = Schemas["LoginRequest"];
export type Profile = Schemas["ProfileOut"];
export type ProfileBody = Schemas["ProfileUpdate"];
export type Consent = Schemas["ConsentOut"];
export type ConsentScope = Consent["scope"];
export type Doctor = Schemas["DoctorListItem"];
export type DoctorProfile = Schemas["DoctorProfileOut"];
export type SlotBody = Schemas["SlotCreate"];
export type Slot = Schemas["SlotOut"];
export type Appointment = Schemas["AppointmentOut"];
export type Invoice = Schemas["InvoiceOut"];
export type InvoiceBody = Schemas["InvoiceCreate"];
export type Payment = Schemas["PaymentOut"];
export type AccessEntry = Schemas["AuditEntryOut"];
export type Drug = Schemas["DrugOut"];
export type Finding = Schemas["Finding"];
export type InteractionResult = Schemas["InteractionResult"];
export type AssistantReply = Schemas["ChatResponse"];
/** What the assistant wrote for the doctor. */
export type DoctorNotes = Schemas["DoctorPage"];
export type LabReport = Schemas["LabReport"];
export type LabRow = Schemas["LabRow"];
/** What the assistant prepared for one tap. */
export type AssistantStep = NonNullable<AssistantReply["action"]>;
export type AssistantStatus = Schemas["AssistantStatus"];
export type RecordAccess = Schemas["RecordAccess"];
export type CardShare = Schemas["CardShareOut"];
export type NewCardShare = Schemas["NewCardShareOut"];
export type CardShareHours = NonNullable<Schemas["CardShareCreate"]["hours"]>;
export type CardVisit = Schemas["CardVisit"];
export type Reading = Schemas["ReadingOut"];
export type ReadingKind = Schemas["Kind"];
export type ReadingBody = Schemas["ReadingCreate"];
export type PatientReadings = Schemas["PatientReadingsOut"];
export type Attention = Schemas["AttentionOut"];
export type ReceivedConsent = Schemas["ReceivedConsentOut"];
export type SharedCard = Schemas["SharedCardOut"];
export type GrantConsentBody = Schemas["ConsentCreate"];

// The error shape comes from app/core/errors.py; it is not in the schema.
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
