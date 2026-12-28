import { useTranslation } from "react-i18next";

import { useFormat } from "../i18n/format";
import type { OfflineCopy } from "../offlineCopy";
import { splitVisits } from "../visits";
import HealthCard from "./HealthCard";
import Notice from "./Notice";
import { useNow } from "./useNow";
import { VisitWith } from "./VisitRow";

/** The card and next visit as this phone last received them. */
export default function SavedCopy({ copy }: { copy: OfflineCopy }) {
  const { t } = useTranslation();
  const format = useFormat();
  const now = useNow();
  const next = splitVisits(copy.upcoming, now).upcoming[0];

  return (
    <>
      <Notice tone="info">
        {t("offline.saved", {
          time: format.dateTime(new Date(copy.savedAt).toISOString()),
        })}
      </Notice>
      <section className="my-8 print:hidden">
        <h2 className="text-ink-muted">{t("home.nextVisit")}</h2>
        {next ? (
          <>
            <p className="mt-1 text-2xl font-medium">
              {format.day(next.starts_at, now)}
              {t("common.comma")}
              {format.time(next.starts_at)}
            </p>
            <p>
              <VisitWith visit={next} />
            </p>
            <p className="text-sm text-ink-muted">
              {t(`visits.status.${next.status}`)}
            </p>
          </>
        ) : (
          <p className="mt-1">{t("offline.noVisit")}</p>
        )}
      </section>
      <HealthCard name={copy.name} facts={copy.facts} visits={copy.visits} />
    </>
  );
}
