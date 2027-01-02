import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { AssistantStep as Step } from "../api/types";
import { useFormat } from "../i18n/format";
import Button, { buttonClass } from "./Button";
import Notice from "./Notice";
import { useNow } from "./useNow";

const PAGES = {
  card: { to: "/card", label: "assistant.step.card" },
  readings: { to: "/readings", label: "readings.open" },
  visits: { to: "/visits", label: "assistant.step.visits" },
};

type ReadingStep = Extract<Step, { type: "save_reading" }>;
type VisitStep = Extract<Step, { type: "book_visit" }>;

/** Saving and booking need a health profile, so the way there is shown. */
function Problem({
  error,
  texts,
}: {
  error: Error;
  texts: Record<string, string>;
}) {
  const { t } = useTranslation();
  const key = errorKey(error, texts);
  return (
    <Notice tone="error">
      <p>{t(key)}</p>
      {key === texts.PROFILE_REQUIRED ? (
        <Link to="/profile" className="mt-1 inline-block py-2 underline">
          {t("assistant.record.openProfile")}
        </Link>
      ) : null}
    </Notice>
  );
}

function SaveReading({ step, open }: { step: ReadingStep; open: boolean }) {
  const { t } = useTranslation();
  const format = useFormat();
  const queryClient = useQueryClient();
  const { kind, value, diastolic } = step;
  const save = useMutation({
    mutationFn: () =>
      api.addReading({
        kind,
        value,
        diastolic,
        measured_at: new Date().toISOString(),
      }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.readings }),
  });
  const flag = save.data?.flag;

  return (
    <>
      <p className="text-ink-muted">{t(`readings.kinds.${kind}`)}</p>
      <p className="mb-5 text-5xl font-medium tracking-tight">
        {/* The upper number stays on the left in Arabic too, as on a meter. */}
        <bdi dir="ltr">
          {format.number(value)}
          {diastolic === null ? null : `/${format.number(diastolic)}`}
        </bdi>{" "}
        <span className="text-base font-normal tracking-normal">
          {t(`readings.units.${kind}`)}
        </span>
      </p>
      {save.error ? (
        <div className="mb-4">
          <Problem
            error={save.error}
            texts={{
              PROFILE_REQUIRED: "readings.errors.profile",
              VALIDATION_ERROR: "readings.errors.invalid",
            }}
          />
        </div>
      ) : null}
      {open && !save.data ? (
        <Button disabled={save.isPending} onClick={() => save.mutate()}>
          {t("assistant.step.save")}
        </Button>
      ) : null}
      <div role="status">
        {save.data ? (
          <p className="font-medium">{t("readings.saved")}</p>
        ) : null}
        {flag ? (
          <div className="mt-4">
            <Notice tone="error">
              <p className="font-medium">{t(`readings.flags.${flag}`)}</p>
              <p>{t(`readings.advice.${flag}`)}</p>
            </Notice>
          </div>
        ) : null}
      </div>
    </>
  );
}

function BookVisit({ step, open }: { step: VisitStep; open: boolean }) {
  const { t } = useTranslation();
  const format = useFormat();
  const now = useNow();
  const queryClient = useQueryClient();
  const book = useMutation({
    mutationFn: api.requestAppointment,
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.appointments }),
  });
  const shown = book.data
    ? step.visits.filter((visit) => visit.slot_id === book.data.slot_id)
    : step.visits;

  return (
    <>
      <ul className="mb-4 divide-y divide-line">
        {shown.map((visit) => {
          const time = format.time(visit.starts_at);
          const day = format.day(visit.starts_at, now);
          return (
            <li
              key={visit.slot_id}
              className="flex flex-wrap items-center justify-between gap-3 py-4"
            >
              <div>
                <p className="text-xl font-medium">
                  {day}
                  {t("common.comma")}
                  {time}
                </p>
                <p className="text-ink-muted">
                  <bdi>{visit.doctor_name ?? t("consents.unknownDoctor")}</bdi>
                  {t("common.comma")}
                  <bdi>{visit.specialty}</bdi>
                </p>
              </div>
              {open && !book.data ? (
                <Button
                  disabled={book.isPending}
                  aria-label={t("book.askFor", { day, time })}
                  onClick={() => book.mutate(visit.slot_id)}
                >
                  {t("assistant.step.book")}
                </Button>
              ) : null}
            </li>
          );
        })}
      </ul>
      {book.error ? (
        <div className="mb-4">
          <Problem
            error={book.error}
            texts={{
              SLOT_UNAVAILABLE: "book.errors.taken",
              404: "book.errors.taken",
              PROFILE_REQUIRED: "book.errors.profile",
            }}
          />
        </div>
      ) : null}
      <div role="status">
        {book.data ? (
          <p className="mb-4 font-medium">{t("book.sent")}</p>
        ) : null}
      </div>
      <Link
        to={book.data ? "/visits" : "/visits/new"}
        className={buttonClass("plain")}
      >
        {t(book.data ? "assistant.step.visits" : "assistant.step.allTimes")}
      </Link>
    </>
  );
}

/**
 * What the assistant prepared. Only a tap here carries it out. `open` is false
 * once the conversation went on, so that a corrected number cannot be saved twice.
 */
export default function AssistantStep({
  step,
  open,
}: {
  step: Step;
  open: boolean;
}) {
  const { t } = useTranslation();
  if (step.type === "save_reading")
    return <SaveReading step={step} open={open} />;
  if (step.type === "book_visit") return <BookVisit step={step} open={open} />;
  const page = PAGES[step.page];
  return (
    <Link to={page.to} className={buttonClass("primary")}>
      {t(page.label)}
    </Link>
  );
}
