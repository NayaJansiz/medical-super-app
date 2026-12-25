import { useQuery } from "@tanstack/react-query";

import * as api from "./api/client";
import { queryKeys } from "./api/query";
import type { Appointment } from "./api/types";

export function useVisits() {
  return useQuery({
    queryKey: queryKeys.appointments,
    queryFn: api.listAppointments,
  });
}

/** Still going to happen, soonest first; and everything else, latest first. */
export function splitVisits(visits: Appointment[], now: number) {
  const start = (visit: Appointment) => new Date(visit.starts_at).getTime();
  const isNext = (visit: Appointment) =>
    (visit.status === "requested" || visit.status === "confirmed") &&
    new Date(visit.ends_at).getTime() > now;
  return {
    upcoming: visits.filter(isNext).sort((a, b) => start(a) - start(b)),
    past: visits
      .filter((visit) => !isNext(visit))
      .sort((a, b) => start(b) - start(a)),
  };
}
