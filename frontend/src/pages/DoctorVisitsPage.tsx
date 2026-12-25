import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Appointment } from "../api/types";
import Button, { buttonClass } from "../components/Button";
import ConfirmButton from "../components/ConfirmButton";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useNow } from "../components/useNow";
import { JoinLink, PastVisits, VisitRow } from "../components/VisitRow";
import { splitDoctorVisits, useVisits, type VisitStep } from "../visits";

const ERRORS = {
  INVALID_TRANSITION: "visits.errors.changed",
  SLOT_STARTED: "visits.errors.startedDoctor",
};

const DONE = {
  confirm: "visits.confirmed",
  cancel: "visits.cancelled",
};

export default function DoctorVisitsPage() {
  const { t } = useTranslation();
  const toast = useToast();
  const now = useNow();
  const queryClient = useQueryClient();
  const visits = useVisits();
  const move = useMutation({
    mutationFn: ({ id, step }: { id: string; step: VisitStep }) =>
      api.moveAppointment(id, step),
    // A completed visit is announced in the page, with the next step.
    onSuccess: (_, { step }) => {
      if (step !== "complete") toast("success", DONE[step]);
    },
    // Reload either way: the patient may have cancelled meanwhile.
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.appointments }),
        queryClient.invalidateQueries({ queryKey: queryKeys.mySlots }),
      ]),
  });
  const { waiting, toFinish, upcoming, past } = splitDoctorVisits(
    visits.data ?? [],
    now,
  );
  const act = (visit: Appointment, step: VisitStep) =>
    move.mutate({ id: visit.id, step });

  const complete = (visit: Appointment) => (
    <ConfirmButton
      label={t("visits.complete")}
      confirmLabel={t("visits.completeConfirm")}
      keepLabel={t("visits.notYet")}
      disabled={move.isPending}
      onConfirm={() => act(visit, "complete")}
    />
  );

  return (
    <>
      <PageHeader title={t("visits.title")} intro={t("visits.introDoctor")} />
      {move.error ? (
        <div className="mb-6">
          <Notice tone="error">{t(errorKey(move.error, ERRORS))}</Notice>
        </div>
      ) : null}
      {move.data?.status === "completed" ? (
        <div className="mb-6">
          <Notice tone="success">
            {t("visits.completed")}{" "}
            <Link to="/invoices" className="font-semibold underline">
              {t("invoices.write")}
            </Link>
          </Notice>
        </div>
      ) : null}
      {visits.isPending ? <Skeleton /> : null}
      {visits.error ? (
        <ErrorState
          error={visits.error}
          onRetry={() => void visits.refetch()}
        />
      ) : null}
      {visits.data &&
      waiting.length + toFinish.length + upcoming.length === 0 ? (
        <EmptyState title={t("visits.none")}>
          <p className="mb-4">{t("visits.noneHintDoctor")}</p>
          <Link to="/times" className={buttonClass("plain")}>
            {t("times.title")}
          </Link>
        </EmptyState>
      ) : null}

      {waiting.length > 0 ? (
        <section className="mb-10">
          <h2 className="text-xl font-medium">{t("visits.waiting")}</h2>
          <ul className="divide-y divide-line">
            {waiting.map((visit) => (
              <VisitRow key={visit.id} visit={visit} now={now}>
                <Button
                  disabled={move.isPending}
                  onClick={() => act(visit, "confirm")}
                >
                  {t("visits.confirm")}
                </Button>
                <ConfirmButton
                  label={t("visits.decline")}
                  confirmLabel={t("visits.declineConfirm")}
                  keepLabel={t("visits.keep")}
                  disabled={move.isPending}
                  onConfirm={() => act(visit, "cancel")}
                />
              </VisitRow>
            ))}
          </ul>
        </section>
      ) : null}

      {toFinish.length > 0 ? (
        <section className="mb-10">
          <h2 className="text-xl font-medium">{t("visits.toFinish")}</h2>
          <ul className="divide-y divide-line">
            {toFinish.map((visit) => (
              <VisitRow key={visit.id} visit={visit} now={now}>
                {complete(visit)}
              </VisitRow>
            ))}
          </ul>
        </section>
      ) : null}

      {upcoming.length > 0 ? (
        <section>
          <h2 className="text-xl font-medium">{t("visits.upcoming")}</h2>
          <ul className="divide-y divide-line">
            {upcoming.map((visit) => (
              <VisitRow key={visit.id} visit={visit} now={now}>
                <JoinLink visit={visit} />
                {/* Once it starts it can only be completed, not cancelled. */}
                {new Date(visit.starts_at).getTime() <= now ? (
                  complete(visit)
                ) : (
                  <ConfirmButton
                    label={t("visits.cancel")}
                    confirmLabel={t("visits.cancelConfirm")}
                    keepLabel={t("visits.keep")}
                    disabled={move.isPending}
                    onConfirm={() => act(visit, "cancel")}
                  />
                )}
              </VisitRow>
            ))}
          </ul>
        </section>
      ) : null}
      <PastVisits visits={past} />
    </>
  );
}
