import { useQuery } from "@tanstack/react-query";

import * as api from "./api/client";
import { queryKeys } from "./api/query";
import type { Appointment } from "./api/types";

type Timed = Pick<Appointment, "starts_at" | "ends_at" | "status">;

export function useVisits() {
  return useQuery({
    queryKey: queryKeys.appointments,
    queryFn: api.listAppointments,
  });
}

/** Still going to happen, soonest first; and everything else, latest first. */
export function splitVisits<Visit extends Timed>(visits: Visit[], now: number) {
  const start = (visit: Visit) => new Date(visit.starts_at).getTime();
  const isNext = (visit: Visit) =>
    (visit.status === "requested" || visit.status === "confirmed") &&
    new Date(visit.ends_at).getTime() > now;
  return {
    upcoming: visits.filter(isNext).sort((a, b) => start(a) - start(b)),
    past: visits
      .filter((visit) => !isNext(visit))
      .sort((a, b) => start(b) - start(a)),
  };
}

export type VisitStep = "confirm" | "cancel" | "complete";

/** A doctor's visits by what the doctor has to do next. */
export function splitDoctorVisits(visits: Appointment[], now: number) {
  const { upcoming, past } = splitVisits(visits, now);
  const started = (visit: Appointment) =>
    new Date(visit.starts_at).getTime() <= now;
  const confirmed = (visit: Appointment) => visit.status === "confirmed";
  const requested = upcoming.filter((visit) => !confirmed(visit));
  return {
    waiting: requested.filter((visit) => !started(visit)),
    upcoming: upcoming.filter(confirmed),
    // Over, but still to be marked as completed.
    toFinish: past.filter(confirmed),
    // The server no longer accepts an answer once the time has started.
    past: [
      ...requested.filter(started),
      ...past.filter((visit) => !confirmed(visit)),
    ],
  };
}
