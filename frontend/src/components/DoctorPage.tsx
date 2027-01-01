import { useQuery } from "@tanstack/react-query";
import { useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import type { DoctorNotes, Reading, ReadingKind } from "../api/types";
import { useFormat } from "../i18n/format";
import Button from "./Button";
import { controlClass } from "./FormField";
import NightPanel, { bigType } from "./NightPanel";
import { ErrorState, Skeleton } from "./states";

const FACTS = [
  "allergies",
  "medication_history",
  "medical_history",
  "surgeries",
] as const;
const KINDS: ReadingKind[] = ["blood_pressure", "blood_sugar", "weight"];
const READINGS_EACH = 3;

/** A text the person can correct. On paper it is plain text. */
function Notes({
  label,
  hint,
  value,
  onChange,
}: {
  label: string;
  hint?: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const id = useId();
  return (
    <section className="border-b border-line py-6 print:py-3">
      <h2 className="text-xl font-medium">
        <label htmlFor={id}>{label}</label>
      </h2>
      {hint ? <p className="mt-1 text-ink-muted print:hidden">{hint}</p> : null}
      <textarea
        id={id}
        dir="auto"
        rows={Math.max(3, value.split("\n").length + 2)}
        className={`${controlClass} mt-3 border-edge text-lg leading-relaxed print:hidden`}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      <p
        aria-hidden="true"
        dir="auto"
        className="mt-2 hidden whitespace-pre-line text-start text-base print:block"
      >
        {value}
      </p>
    </section>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid break-inside-avoid gap-1 border-b border-line py-4 sm:grid-cols-[13rem_1fr] sm:gap-8 print:grid-cols-[12rem_1fr] print:py-2">
      <dt className="text-ink-muted">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

function LatestReadings({ readings }: { readings: Reading[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  return (
    <ul>
      {readings.map(({ id, value, diastolic, measured_at }) => (
        <li key={id}>
          <bdi dir="ltr" className="font-medium">
            {format.number(value)}
            {diastolic === null ? null : `/${format.number(diastolic)}`}
          </bdi>
          {t("common.comma")}
          {format.dateTime(measured_at)}
        </li>
      ))}
    </ul>
  );
}

/**
 * What the person said, what to ask, and what the record says, on one page for
 * the doctor. It is not stored: leaving the assistant forgets it.
 */
export default function DoctorPage({
  name,
  notes,
  onBack,
}: {
  name: string;
  notes: DoctorNotes;
  onBack: () => void;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const [story, setStory] = useState(notes.story.join("\n"));
  const [questions, setQuestions] = useState(notes.questions.join("\n"));
  const [today] = useState(() => new Date().toISOString());
  const profile = useQuery({
    queryKey: queryKeys.card,
    queryFn: api.getMyProfile,
    gcTime: 0,
  });
  const readings = useQuery({
    queryKey: queryKeys.readings,
    queryFn: api.listReadings,
  });
  // Without an allergy the page would say there is none, so all or nothing.
  const error = profile.error ?? readings.error;
  const ready = profile.isSuccess && readings.isSuccess;

  return (
    <>
      <div className="mb-6 flex flex-wrap gap-3 print:hidden">
        <Button disabled={!ready} onClick={() => window.print()}>
          {t("card.print")}
        </Button>
        <Button variant="plain" onClick={onBack}>
          {t("assistant.doctor.back")}
        </Button>
      </div>
      <article>
        <NightPanel compact>
          <div className="relative pb-28 sm:pb-0 print:pb-0">
            <h1>{t("assistant.doctor.title")}</h1>
            <p className={`${bigType} mt-4 print:mt-1 print:text-3xl`}>
              <bdi>{name}</bdi>
            </p>
            <p className="mt-2 text-night-muted print:text-ink-muted">
              {format.date(today)}
            </p>
          </div>
        </NightPanel>
        <Notes
          label={t("assistant.doctor.story")}
          hint={t("assistant.doctor.hint")}
          value={story}
          onChange={setStory}
        />
        <Notes
          label={t("assistant.doctor.questions")}
          value={questions}
          onChange={setQuestions}
        />
        {error ? (
          <div className="mt-6 print:hidden">
            <ErrorState
              error={error}
              onRetry={() => {
                void profile.refetch();
                void readings.refetch();
              }}
            />
          </div>
        ) : null}
        {!error && !ready ? <Skeleton lines={4} /> : null}
        {!error && ready ? (
          <section className="pt-6 print:pt-3">
            <h2 className="text-xl font-medium">
              {t("assistant.doctor.record")}
            </h2>
            <dl className="mt-2">
              {FACTS.map((fact) => (
                <Row key={fact} label={t(`profile.fields.${fact}`)}>
                  <p
                    dir="auto"
                    className="whitespace-pre-line break-words text-left rtl:text-right"
                  >
                    {profile.data?.[fact]?.trim() || t("card.notRecorded")}
                  </p>
                </Row>
              ))}
              {KINDS.map((kind) => {
                const latest = readings.data
                  .filter((reading) => reading.kind === kind)
                  .slice(0, READINGS_EACH);
                return latest.length ? (
                  <Row
                    key={kind}
                    label={t("readings.value", {
                      kind: t(`readings.kinds.${kind}`),
                      unit: t(`readings.units.${kind}`),
                    })}
                  >
                    <LatestReadings readings={latest} />
                  </Row>
                ) : null;
              })}
            </dl>
          </section>
        ) : null}
        <p className="mt-6 max-w-prose text-sm print:mt-3 print:max-w-none">
          {t("assistant.doctor.note")}
        </p>
      </article>
    </>
  );
}
