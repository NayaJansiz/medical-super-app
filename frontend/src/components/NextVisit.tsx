import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { Appointment } from "../api/types";
import { useFormat } from "../i18n/format";
import { useVisits } from "../visits";
import Heartbeats from "./Heartbeats";
import { ErrorState } from "./states";
import { useNow } from "./useNow";
import { VisitWith } from "./VisitRow";

/** The dark panel on the home page: the next visit, or what to do instead. */
export default function NextVisit({
  pick,
  action,
}: {
  pick: (visits: Appointment[], now: number) => Appointment | undefined;
  action: (next: Appointment | undefined) => ReactNode;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const now = useNow();
  const visits = useVisits();

  if (visits.error) {
    return (
      <ErrorState error={visits.error} onRetry={() => void visits.refetch()} />
    );
  }
  const next = pick(visits.data ?? [], now);

  return (
    <section
      aria-busy={visits.isPending}
      className="on-night relative flex min-h-[29rem] flex-col justify-between gap-10 overflow-hidden rounded-3xl bg-night p-6 text-white sm:min-h-96 sm:p-10"
    >
      <Heartbeats horizon={0.44} />
      {visits.isPending ? (
        <p role="status" className="relative text-night-muted">
          {t("common.loading")}
        </p>
      ) : (
        <>
          <div className="relative">
            <h2 className="text-night-muted">{t("home.nextVisit")}</h2>
            <p className="mt-1 max-w-xl text-4xl font-medium leading-tight tracking-tight [text-wrap:balance] sm:text-6xl sm:leading-[1.1] rtl:leading-relaxed rtl:tracking-normal">
              {next ? (
                <>
                  {format.day(next.starts_at, now)}
                  {t("common.comma")}
                  {format.time(next.starts_at)}
                </>
              ) : (
                t("home.noVisit")
              )}
            </p>
            {next ? (
              <div className="mt-3">
                <p className="text-xl font-medium">
                  <VisitWith visit={next} />
                </p>
                <p className="text-night-muted">
                  {t(`visits.status.${next.status}`)}
                </p>
              </div>
            ) : null}
          </div>
          <div className="relative">{action(next)}</div>
        </>
      )}
    </section>
  );
}
