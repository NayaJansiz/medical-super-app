import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import { buttonClass } from "../components/Button";
import ConfirmButton from "../components/ConfirmButton";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useNow } from "../components/useNow";
import { JoinLink, PastVisits, VisitRow } from "../components/VisitRow";
import { useOfflineCopy } from "../useOfflineCopy";
import { splitVisits, useVisits } from "../visits";

const ERRORS = {
  INVALID_TRANSITION: "visits.errors.changed",
  SLOT_STARTED: "visits.errors.started",
};

export default function VisitsPage() {
  const { t } = useTranslation();
  const toast = useToast();
  const now = useNow();
  const queryClient = useQueryClient();
  const visits = useVisits();
  useOfflineCopy();
  const cancel = useMutation({
    mutationFn: (id: string) => api.moveAppointment(id, "cancel"),
    onSuccess: () => toast("success", "visits.cancelled"),
    // Reload either way: the doctor may have changed it meanwhile.
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.appointments }),
  });
  const { upcoming, past } = splitVisits(visits.data ?? [], now);

  return (
    <>
      <PageHeader title={t("visits.title")} intro={t("visits.intro")} />
      <div className="flex flex-wrap gap-2">
        <Link to="/visits/new" className={buttonClass("primary")}>
          {t("visits.book")}
        </Link>
        <Link to="/visits/invoices" className={buttonClass("plain")}>
          {t("invoices.title")}
        </Link>
      </div>

      <h2 className="mt-10 text-xl font-medium">{t("visits.upcoming")}</h2>
      {cancel.error ? (
        <div className="mt-4">
          <Notice tone="error">{t(errorKey(cancel.error, ERRORS))}</Notice>
        </div>
      ) : null}
      <div className="mt-4">
        {visits.isPending ? <Skeleton /> : null}
        {visits.error ? (
          <ErrorState
            error={visits.error}
            onRetry={() => void visits.refetch()}
          />
        ) : null}
        {visits.data && upcoming.length === 0 ? (
          <EmptyState title={t("visits.none")}>
            {t("visits.noneHint")}
          </EmptyState>
        ) : null}
      </div>
      <ul className="divide-y divide-line">
        {upcoming.map((visit) => (
          <VisitRow key={visit.id} visit={visit} now={now}>
            <JoinLink visit={visit} />
            {/* The server refuses to cancel a visit that has started. */}
            {new Date(visit.starts_at).getTime() <= now ? null : (
              <ConfirmButton
                label={t("visits.cancel")}
                confirmLabel={t("visits.cancelConfirm")}
                keepLabel={t("visits.keep")}
                disabled={cancel.isPending}
                onConfirm={() => cancel.mutate(visit.id)}
              />
            )}
          </VisitRow>
        ))}
      </ul>

      <PastVisits visits={past} />
    </>
  );
}
