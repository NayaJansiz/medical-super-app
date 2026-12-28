import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import { ApiError } from "../api/types";
import Brand from "../components/Brand";
import DemoNote from "../components/DemoNote";
import HealthCard from "../components/HealthCard";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { usePageTitle } from "../components/usePageTitle";
import { useFormat } from "../i18n/format";

/** What someone sees after scanning a patient's code. No account needed. */
export default function SharedCardPage() {
  const { t } = useTranslation();
  const format = useFormat();
  const token = useLocation().hash.slice(1);
  usePageTitle(t("shared.title"));
  // Every load is one entry in the patient's access log, so load once.
  const card = useQuery({
    queryKey: queryKeys.sharedCard(token),
    queryFn: () => api.openSharedCard(token),
    enabled: token !== "",
    retry: false,
    gcTime: 0,
    staleTime: Infinity,
    refetchOnReconnect: false,
    refetchOnWindowFocus: false,
  });
  const ended =
    token === "" ||
    (card.error instanceof ApiError &&
      (card.error.status === 404 || card.error.status === 400));

  return (
    <div className="min-h-screen">
      <header className="flex items-center justify-between bg-sand px-4 py-2 sm:px-8 print:hidden">
        <Brand />
        <LanguageSwitcher />
      </header>
      <DemoNote />
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-8 print:max-w-none print:p-0 print:pt-6">
        <h1 className="sr-only">{t("shared.title")}</h1>
        {ended ? (
          <EmptyState title={t("shared.ended")}>
            {t("shared.endedHint")}
          </EmptyState>
        ) : null}
        {!ended && card.isPending ? <Skeleton lines={4} /> : null}
        {!ended && card.error ? (
          <ErrorState error={card.error} onRetry={() => void card.refetch()} />
        ) : null}
        {card.data ? (
          <>
            <p className="mb-6 text-ink-muted print:hidden">
              {t("shared.until", {
                time: format.dateTime(card.data.expires_at),
              })}
            </p>
            <HealthCard
              name={card.data.full_name ?? t("visits.unknownPatient")}
              facts={card.data}
              visits={card.data.visits}
            />
          </>
        ) : null}
      </main>
    </div>
  );
}
