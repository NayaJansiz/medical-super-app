import type { Slot } from "./api/types";
import { dayKey } from "./i18n/format";

export function groupByDay(slots: Slot[]): Slot[][] {
  const days = new Map<string, Slot[]>();
  for (const slot of slots) {
    const key = dayKey(slot.starts_at);
    days.set(key, [...(days.get(key) ?? []), slot]);
  }
  return [...days.values()];
}

/**
 * Back to back visits between two times on one day, in the doctor's own time
 * zone. `date` is YYYY-MM-DD; `from` and `to` are HH:MM.
 */
export function planSlots(
  date: string,
  from: string,
  to: string,
  minutes: number,
): { starts_at: string; ends_at: string }[] {
  const length = minutes * 60_000;
  const end = new Date(`${date}T${to}`).getTime();
  const slots = [];
  // An empty or wrong value is NaN, which makes this loop add nothing.
  for (
    let start = new Date(`${date}T${from}`).getTime();
    start + length <= end;
    start += length
  ) {
    slots.push({
      starts_at: new Date(start).toISOString(),
      ends_at: new Date(start + length).toISOString(),
    });
  }
  return slots;
}
