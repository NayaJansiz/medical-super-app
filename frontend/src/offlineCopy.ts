import type { Appointment, CardVisit, Profile } from "./api/types";
import type { CardFacts } from "./components/HealthCard";
import { splitVisits } from "./visits";

/**
 * The one thing kept on the phone: the health card and the next visit, for
 * when there is no internet. It is erased at log out, because phones are
 * shared. Everything else needs the server.
 */
const KEY = "offline-copy-v1";
const KEEP_DAYS = 30;
const CARD_VISITS = 5;

export type NextVisitCopy = Pick<
  Appointment,
  "starts_at" | "ends_at" | "status" | "doctor_name" | "specialty"
>;

export interface OfflineCopy {
  userId: string;
  name: string;
  facts: CardFacts | null;
  /** Completed, newest first. */
  visits: CardVisit[];
  /** Soonest first, so the next one is known even some days later. */
  upcoming: NextVisitCopy[];
  /** When the server gave us this. */
  savedAt: number;
}

export const factsOf = (profile: Profile | null): CardFacts | null =>
  profile && {
    allergies: profile.allergies,
    medical_history: profile.medical_history,
    medication_history: profile.medication_history,
    surgeries: profile.surgeries,
    updated_at: profile.updated_at,
  };

/** The latest completed visits, as the card lists them. */
export function cardVisits(visits: Appointment[]): CardVisit[] {
  return splitVisits(visits, Date.now())
    .past.filter((visit) => visit.status === "completed")
    .slice(0, CARD_VISITS)
    .map(({ starts_at, doctor_name, specialty }) => ({
      starts_at,
      doctor_name,
      specialty,
    }));
}

export function writeCopy(copy: OfflineCopy): void {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(copy));
  } catch {
    // Storage is full or blocked. An older copy must not pass for this one.
    eraseCopy();
  }
}

export function eraseCopy(): void {
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    // Storage is blocked, so nothing was ever saved.
  }
}

export function readCopy(): OfflineCopy | null {
  try {
    const saved = window.localStorage.getItem(KEY);
    if (!saved) return null;
    const copy = JSON.parse(saved) as OfflineCopy;
    const age = Date.now() - copy.savedAt;
    if (age < KEEP_DAYS * 24 * 60 * 60 * 1000) return copy;
  } catch {
    // Not readable: treat it like one that is too old.
  }
  eraseCopy();
  return null;
}

/** After the patient changes the profile, so the copy never lags behind. */
export function updateCopyFacts(profile: Profile): void {
  const copy = readCopy();
  if (copy) writeCopy({ ...copy, facts: factsOf(profile) });
}
