import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Appointment } from "../api/types";
import { buttonClass } from "../components/Button";
import ConfirmButton from "../components/ConfirmButton";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useNow } from "../components/useNow";
import { useFormat } from "../i18n/format";
import { splitVisits, useVisits } from "../visits";

const ERRORS = {
  INVALID_TRANSITION: "visits.errors.changed",
  SLOT_STARTED: "visits.errors.started",
};

function UpcomingVisit({
  visit,
  now,
  busy,
  onCancel,
}: {
  visit: Appointment;
  now: number;
  busy: boolean;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const started = new Date(visit.starts_at).getTime() <= now;

  return (
    <li className="flex flex-wrap items-end justify-between gap-5 py-6">
      <div>
        <p className="text-2xl font-medium tracking-tight sm:text-3xl rtl:tracking-normal">
          {format.day(visit.starts_at, now)}
          {t("common.comma")}
          {format.time(visit.starts_at)}
        </p>
        <p className="mt-1">
          <bdi>{visit.doctor_name ?? t("consents.unknownDoctor")}</bdi>
          {t("common.comma")}
          <bdi>{visit.specialty}</bdi>
        </p>
        <p
          className={`text-sm ${visit.status === "confirmed" ? "text-accent" : "text-ink-muted"}`}
        >
          {t(`visits.status.${visit.status}`)}
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        {visit.jitsi_url ? (
          <a
            href={visit.jitsi_url}
            target="_blank"
            rel="noreferrer"
            className={buttonClass("primary")}
          >
            {t("visits.join")}
          </a>
        ) : null}
        {/* The server refuses to cancel a visit that has started. */}
        {started ? null : (
          <ConfirmButton
            label={t("visits.cancel")}
            confirmLabel={t("visits.cancelConfirm")}
            keepLabel={t("visits.keep")}
            disabled={busy}
            onConfirm={onCancel}
          />
        )}
      </div>
    </li>
  );
}

function PastVisit({ visit }: { visit: Appointment }) {
  const { t } = useTranslation();
  const format = useFormat();
  // Its time passed and the doctor never answered.
  const status = visit.status === "requested" ? "missed" : visit.status;
  return (
    <li className="py-4">
      <p>
        <bdi>{visit.doctor_name ?? t("consents.unknownDoctor")}</bdi>
        {t("common.comma")}
        <bdi>{visit.specialty}</bdi>
      </p>
      <p className="text-sm text-ink-muted">
        {format.dateTime(visit.starts_at)}
        {t("common.comma")}
        {t(`visits.status.${status}`)}
      </p>
    </li>
  );
}

export default function VisitsPage() {
  const { t } = useTranslation();
  const toast = useToast();
  const now = useNow();
  const queryClient = useQueryClient();
  const visits = useVisits();
  const cancel = useMutation({
    mutationFn: api.cancelAppointment,
    onSuccess: () => toast("success", "visits.cancelled"),
    // Reload either way: the doctor may have changed it meanwhile.
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.appointments }),
  });
  const { upcoming, past } = splitVisits(visits.data ?? [], now);

  return (
    <>
      <PageHeader title={t("visits.title")} intro={t("visits.intro")} />
      <Link to="/visits/new" className={buttonClass("primary")}>
        {t("visits.book")}
      </Link>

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
          <UpcomingVisit
            key={visit.id}
            visit={visit}
            now={now}
            busy={cancel.isPending}
            onCancel={() => cancel.mutate(visit.id)}
          />
        ))}
      </ul>

      {past.length > 0 ? (
        <>
          <h2 className="mt-10 text-xl font-medium">{t("visits.past")}</h2>
          <ul className="divide-y divide-line">
            {past.map((visit) => (
              <PastVisit key={visit.id} visit={visit} />
            ))}
          </ul>
        </>
      ) : null}
    </>
  );
}
