import type { LabRow } from "./api/types";

export type Place = "below" | "above" | "inside" | "unknown";

/** Against the range printed on the report. The ends belong to the range. */
export function placeOf({ value, low, high }: LabRow): Place {
  if (!Number.isFinite(value)) return "unknown";
  if (low !== null && value < low) return "below";
  if (high !== null && value > high) return "above";
  return low === null && high === null ? "unknown" : "inside";
}
