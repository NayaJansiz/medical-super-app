import type { ReactNode } from "react";

import Heartbeats from "./Heartbeats";

/** For the one sentence that a dark panel is about. */
export const bigType =
  "max-w-2xl break-words text-4xl font-medium leading-tight tracking-tight [text-wrap:balance] sm:text-6xl sm:leading-[1.1] rtl:leading-relaxed rtl:tracking-normal";

/**
 * The dark panel with the heartbeats: a page's main thing, at most one per
 * page. `compact` when something below it matters more.
 */
export default function NightPanel({
  compact = false,
  busy,
  children,
}: {
  compact?: boolean;
  busy?: boolean;
  children: ReactNode;
}) {
  return (
    <section
      aria-busy={busy}
      className={`on-night relative flex flex-col justify-between overflow-hidden rounded-3xl bg-night p-6 text-white sm:p-10 print:overflow-visible print:rounded-none print:bg-white print:p-0 print:text-ink ${
        compact ? "gap-8" : "min-h-[29rem] gap-10 sm:min-h-96"
      }`}
    >
      <Heartbeats horizon={0.44} />
      {children}
    </section>
  );
}
