import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "./types";

export const queryKeys = {
  me: ["me"] as const,
  registration: ["registration"] as const,
  profile: ["profile"] as const,
  card: ["card"] as const,
  offlineCopy: ["offlineCopy"] as const,
  cardShares: ["cardShares"] as const,
  sharedCard: (token: string) => ["sharedCard", token] as const,
  readings: ["readings"] as const,
  patientReadings: (id: string) => ["patientReadings", id] as const,
  attention: ["attention"] as const,
  receivedConsents: ["receivedConsents"] as const,
  consents: ["consents"] as const,
  doctors: ["doctors"] as const,
  slots: (doctorId: string) => ["slots", doctorId] as const,
  doctorProfile: ["doctorProfile"] as const,
  mySlots: ["mySlots"] as const,
  appointments: ["appointments"] as const,
  invoices: ["invoices"] as const,
  payments: ["payments"] as const,
  accessLog: ["accessLog"] as const,
  assistant: ["assistant"] as const,
  assistantRecord: ["assistantRecord"] as const,
  drugs: (text: string) => ["drugs", text] as const,
  drug: (id: string) => ["drug", id] as const,
  drugAlternatives: (id: string) => ["drugAlternatives", id] as const,
};

// Try again only when a second attempt could help: no network, or a server
// that is waking up. "Not found" and "not allowed" will not change.
export function shouldRetry(failures: number, error: Error): boolean {
  if (!navigator.onLine) return false;
  if (failures >= 2 || !(error instanceof ApiError)) return false;
  return error.status === 0 || error.status >= 502;
}

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      // "always": without internet, fail and say so. The default waits for the
      // connection and shows "loading" until then.
      queries: {
        retry: shouldRetry,
        staleTime: 30_000,
        networkMode: "always",
        refetchOnReconnect: true,
      },
      // Never repeat a write on its own: it may already have been saved.
      mutations: { retry: false, networkMode: "always" },
    },
  });
}
