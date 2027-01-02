import {
  ApiError,
  type AccessEntry,
  type Appointment,
  type AssistantReply,
  type AssistantStatus,
  type DoctorNotes,
  type LabReport,
  type RecordAccess,
  type Attention,
  type PatientReadings,
  type Reading,
  type ReadingBody,
  type ReceivedConsent,
  type CardShare,
  type CardShareHours,
  type NewCardShare,
  type SharedCard,
  type Doctor,
  type DoctorProfile,
  type Drug,
  type InteractionResult,
  type SlotBody,
  type Invoice,
  type InvoiceBody,
  type Payment,
  type Slot,
  type ApiErrorBody,
  type Consent,
  type GrantConsentBody,
  type LoginBody,
  type Profile,
  type ProfileBody,
  type RegisterBody,
  type RegistrationMode,
  type User,
} from "./types";

const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";
const BASE = "/api/v1";

// ---------- Real API ----------

let onSessionEnded: () => void = () => undefined;

/** Called when the server says 401 to someone we believed was signed in. */
export function setSessionEndedHandler(handler: () => void): void {
  onSessionEnded = handler;
}

// For these, 401 means "wrong password" or "not signed in yet".
const EXPECTED_401 = ["/auth/login", "/me"];

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError(0, "NETWORK", "Network error");
  }

  if (!response.ok) {
    let code = "GENERIC";
    let message = "Request failed";
    let details: unknown = null;
    try {
      const body = (await response.json()) as ApiErrorBody;
      code = body.error.code;
      message = body.error.message;
      details = body.error.details;
    } catch {
      // Response was not in the agreed error shape; keep the defaults.
    }
    if (response.status === 401 && !EXPECTED_401.includes(path)) {
      onSessionEnded();
    }
    throw new ApiError(response.status, code, message, details);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

// ---------- Mock API (fake data only) ----------

interface MockAccount {
  user: User;
  password: string;
}

const mockAccounts = new Map<string, MockAccount>();
let mockSession: User | null = null;

function delay(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 400));
}

async function mockRegister(body: RegisterBody): Promise<User> {
  await delay();
  const key = body.email.trim().toLowerCase();
  if (mockAccounts.has(key)) {
    throw new ApiError(409, "EMAIL_TAKEN", "Email already used");
  }
  const user: User = {
    id: String(mockAccounts.size + 1),
    email: key,
    full_name: body.full_name,
    role: body.role,
  };
  mockAccounts.set(key, { user, password: body.password });
  return user;
}

async function mockLogin(body: LoginBody): Promise<User> {
  await delay();
  const account = mockAccounts.get(body.email.trim().toLowerCase());
  if (!account || account.password !== body.password) {
    throw new ApiError(401, "INVALID_CREDENTIALS", "Wrong email or password");
  }
  mockSession = account.user;
  return account.user;
}

async function mockLogout(): Promise<void> {
  await delay();
  mockSession = null;
}

async function mockMe(): Promise<User> {
  await delay();
  if (!mockSession) {
    throw new ApiError(401, "UNAUTHORIZED", "Not logged in");
  }
  return mockSession;
}

// ---------- Public API (used by the screens) ----------

export async function registrationMode(): Promise<RegistrationMode> {
  if (USE_MOCK) return "open";
  const info = await request<{ mode: RegistrationMode }>("/auth/registration");
  return info.mode;
}

export function register(body: RegisterBody): Promise<User> {
  if (USE_MOCK) return mockRegister(body);
  return request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function login(body: LoginBody): Promise<User> {
  if (USE_MOCK) return mockLogin(body);
  return request<User>("/auth/login", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function logout(): Promise<void> {
  if (USE_MOCK) return mockLogout();
  return request<void>("/auth/logout", { method: "POST" });
}

export function me(): Promise<User> {
  if (USE_MOCK) return mockMe();
  return request<User>("/me");
}

// The patient's own profile. No mock: these need the real API.
// 404 means "nothing saved yet".
async function orNull<T>(answer: Promise<T>): Promise<T | null> {
  try {
    return await answer;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export function getMyProfile(): Promise<Profile | null> {
  return orNull(request<Profile>("/patients/me/profile"));
}

export function saveMyProfile(body: ProfileBody): Promise<Profile> {
  return request<Profile>("/patients/me/profile", {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export function listReadings(): Promise<Reading[]> {
  return request<Reading[]>("/patients/me/readings");
}

export function addReading(body: ReadingBody): Promise<Reading> {
  return request<Reading>("/patients/me/readings", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function removeReading(id: string): Promise<void> {
  return request<void>(`/patients/me/readings/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

/** For a doctor, while the patient allows it. */
export function getPatientReadings(id: string): Promise<PatientReadings> {
  return request<PatientReadings>(
    `/patients/${encodeURIComponent(id)}/readings`,
  );
}

export function listAttention(): Promise<Attention[]> {
  return request<Attention[]>("/readings/attention");
}

/** Patients who share their record with this doctor right now. */
export function listReceivedConsents(): Promise<ReceivedConsent[]> {
  return request<ReceivedConsent[]>("/consents/received");
}

export function listConsents(): Promise<Consent[]> {
  return request<Consent[]>("/consents");
}

export function grantConsent(body: GrantConsentBody): Promise<Consent> {
  return request<Consent>("/consents", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function revokeConsent(id: string): Promise<Consent> {
  return request<Consent>(`/consents/${encodeURIComponent(id)}/revoke`, {
    method: "POST",
  });
}

export function listCardShares(): Promise<CardShare[]> {
  return request<CardShare[]>("/card-shares");
}

/** The only answer that holds the code. */
export function shareCard(hours: CardShareHours): Promise<NewCardShare> {
  return request<NewCardShare>("/card-shares", {
    method: "POST",
    body: JSON.stringify({ hours }),
  });
}

export function cancelCardShare(id: string): Promise<void> {
  return request<void>(`/card-shares/${encodeURIComponent(id)}/revoke`, {
    method: "POST",
  });
}

/** For someone without an account who holds a code. */
export function openSharedCard(token: string): Promise<SharedCard> {
  return request<SharedCard>("/card-shares/open", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

export function listDoctors(): Promise<Doctor[]> {
  return request<Doctor[]>("/doctors");
}

export function listSlots(doctorId: string): Promise<Slot[]> {
  return request<Slot[]>(`/doctors/${encodeURIComponent(doctorId)}/slots`);
}

const VISITS_PAGE = 200;

// The server sends the oldest first, so one page could leave out the visits
// that are still to come. Read all of them.
export async function listAppointments(): Promise<Appointment[]> {
  const all: Appointment[] = [];
  for (;;) {
    const page = await request<Appointment[]>(
      `/appointments?limit=${VISITS_PAGE}&offset=${all.length}`,
    );
    all.push(...page);
    if (page.length < VISITS_PAGE) return all;
  }
}

export function requestAppointment(slotId: string): Promise<Appointment> {
  return request<Appointment>("/appointments", {
    method: "POST",
    body: JSON.stringify({ slot_id: slotId }),
  });
}

export function moveAppointment(
  id: string,
  step: "confirm" | "cancel" | "complete",
): Promise<Appointment> {
  return request<Appointment>(
    `/appointments/${encodeURIComponent(id)}/${step}`,
    { method: "POST" },
  );
}

export function getDoctorProfile(): Promise<DoctorProfile | null> {
  return orNull(request<DoctorProfile>("/doctors/me/profile"));
}

export function saveDoctorProfile(specialty: string): Promise<DoctorProfile> {
  return request<DoctorProfile>("/doctors/me/profile", {
    method: "PUT",
    body: JSON.stringify({ specialty }),
  });
}

export function listMySlots(): Promise<Slot[]> {
  return request<Slot[]>("/doctors/me/slots");
}

/** Adds times one by one. Those that overlap an existing time are skipped. */
export async function addSlots(
  slots: SlotBody[],
): Promise<{ added: number; overlapping: number }> {
  let overlapping = 0;
  for (const slot of slots) {
    try {
      await request<Slot>("/doctors/me/slots", {
        method: "POST",
        body: JSON.stringify(slot),
      });
    } catch (error) {
      if (!(error instanceof ApiError && error.code === "SLOT_OVERLAP")) {
        throw error;
      }
      overlapping += 1;
    }
  }
  return { added: slots.length - overlapping, overlapping };
}

export function deleteSlot(id: string): Promise<void> {
  return request<void>(`/doctors/me/slots/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export function listInvoices(): Promise<Invoice[]> {
  return request<Invoice[]>("/invoices");
}

export function createInvoice(body: InvoiceBody): Promise<Invoice> {
  return request<Invoice>("/invoices", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/** The doctor says the full amount was received in cash. */
export function payInvoice(id: string): Promise<Invoice> {
  return request<Invoice>(`/invoices/${encodeURIComponent(id)}/pay`, {
    method: "POST",
  });
}

export function listPayments(): Promise<Payment[]> {
  return request<Payment[]>("/payments");
}

export const ACCESS_LOG_PAGE = 20;

/** What other people did with my record, newest first. */
export function listAccessLog(offset: number): Promise<AccessEntry[]> {
  return request<AccessEntry[]>(
    `/audit-logs/me?others_only=true&limit=${ACCESS_LOG_PAGE}&offset=${offset}`,
  );
}

export async function assistantAvailable(): Promise<boolean> {
  return (await request<AssistantStatus>("/assistant/status")).available;
}

/** Whether the assistant may use my own record. */
export async function recordAccess(): Promise<boolean> {
  return (await request<RecordAccess>("/assistant/record-access")).allowed;
}

export async function setRecordAccess(allowed: boolean): Promise<boolean> {
  const access = await request<RecordAccess>("/assistant/record-access", {
    method: "PUT",
    body: JSON.stringify({ allowed }),
  });
  return access.allowed;
}

/** `history`: what was said before, oldest first. The server does not keep it. */
export function askAssistant(
  question: string,
  history: { question: string; answer: string }[],
): Promise<AssistantReply> {
  return request<AssistantReply>("/assistant/chat", {
    method: "POST",
    body: JSON.stringify({ question, history }),
  });
}

/** `image`: a JPEG in base64. The server keeps neither it nor the results. */
export function readLabPhoto(image: string): Promise<LabReport> {
  return request<LabReport>("/assistant/lab-photo", {
    method: "POST",
    body: JSON.stringify({ image }),
  });
}

/** Notes from the conversation, in the language of the screen. */
export function writeDoctorPage(
  history: { question: string; answer: string }[],
  language: string,
): Promise<DoctorNotes> {
  return request<DoctorNotes>("/assistant/doctor-page", {
    method: "POST",
    body: JSON.stringify({
      history,
      language: language === "ar" ? "ar" : "en",
    }),
  });
}

export const DRUGS_PAGE = 25;

/** By brand or active ingredient. The server wants at least two letters. */
export function searchDrugs(text: string, offset: number): Promise<Drug[]> {
  return request<Drug[]>(
    `/drugs?q=${encodeURIComponent(text)}&limit=${DRUGS_PAGE}&offset=${offset}`,
  );
}

export function getDrug(id: string): Promise<Drug> {
  return request<Drug>(`/drugs/${encodeURIComponent(id)}`);
}

/** Same active ingredient, same strength. */
export function listAlternatives(id: string): Promise<Drug[]> {
  return request<Drug[]>(`/drugs/${encodeURIComponent(id)}/alternatives`);
}

export function checkDrugs(ids: string[]): Promise<InteractionResult> {
  return request<InteractionResult>("/interactions/check", {
    method: "POST",
    body: JSON.stringify({ drug_ids: ids }),
  });
}
