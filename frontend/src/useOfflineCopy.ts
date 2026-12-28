import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { useEffect } from "react";

import * as api from "./api/client";
import { queryKeys } from "./api/query";
import type { Appointment, Profile } from "./api/types";
import { useAuth } from "./auth/AuthContext";
import { cardVisits, factsOf, writeCopy } from "./offlineCopy";
import { splitVisits, useVisits } from "./visits";

/** Saves the copy each time both answers have arrived. */
export function useSaveCopy(
  profile: UseQueryResult<Profile | null>,
  visits: UseQueryResult<Appointment[]>,
): void {
  const { user } = useAuth();
  const facts = profile.data;
  const list = visits.data;
  // As old as its older half.
  const savedAt = Math.min(profile.dataUpdatedAt, visits.dataUpdatedAt);

  useEffect(() => {
    if (user?.role !== "patient" || facts === undefined || !list) return;
    writeCopy({
      userId: user.id,
      name: user.full_name,
      facts: factsOf(facts),
      visits: cardVisits(list),
      upcoming: splitVisits(list, Date.now()).upcoming.map((visit) => ({
        starts_at: visit.starts_at,
        ends_at: visit.ends_at,
        status: visit.status,
        doctor_name: visit.doctor_name,
        specialty: visit.specialty,
      })),
      savedAt,
    });
  }, [user, facts, list, savedAt]);
}

/** Keeps the copy fresh from pages that do not show the card themselves. */
export function useOfflineCopy(): void {
  const profile = useQuery({
    queryKey: queryKeys.offlineCopy,
    queryFn: api.getMyProfile,
    gcTime: 0,
  });
  useSaveCopy(profile, useVisits());
}
