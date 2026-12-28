import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { CardVisit } from "../api/types";
import type { Language } from "../i18n";
import { dateIn } from "../i18n/format";
import NightPanel, { bigType } from "./NightPanel";

// Allergies first: the most urgent thing for someone who does not know you.
const FIELDS = [
  "allergies",
  "medical_history",
  "medication_history",
  "surgeries",
] as const;

/** What the card shows, whoever is looking at it. */
export interface CardFacts extends Record<
  (typeof FIELDS)[number],
  string | null
> {
  updated_at: string;
}

/**
 * The same words in both languages, because the reader may not share the
 * patient's. The one the app is set to comes first.
 */
function Both({
  text,
  date,
  firstClass = "",
  secondClass = "text-ink-muted",
}: {
  text: string;
  /** ISO time, given to the text as {{date}}. */
  date?: string;
  firstClass?: string;
  secondClass?: string;
}) {
  const { i18n } = useTranslation();
  const order: Language[] =
    i18n.language === "ar" ? ["ar", "en"] : ["en", "ar"];
  return order.map((language, position) => (
    <span
      key={language}
      lang={language}
      className={`block ${position === 0 ? firstClass : secondClass}`}
    >
      <bdi>
        {i18n.getFixedT(language)(text, {
          date: date ? dateIn(language, date) : undefined,
        })}
      </bdi>
    </span>
  ));
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid break-inside-avoid gap-3 border-b border-line py-6 sm:grid-cols-[15rem_1fr] sm:gap-10 print:grid-cols-[12rem_1fr] print:py-2.5">
      <dt>
        <Both text={label} firstClass="font-medium" />
      </dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

function NotRecorded() {
  return <Both text="card.notRecorded" firstClass="text-ink-muted" />;
}

export default function HealthCard({
  name,
  facts,
  visits,
}: {
  name: string;
  /** Null when nothing was ever written. */
  facts: CardFacts | null;
  visits: CardVisit[];
}) {
  return (
    <article>
      <NightPanel compact>
        {/* Room below the name on a phone, so the picture is not behind it. */}
        <div className="relative pb-36 sm:pb-0 print:pb-0">
          <p>
            <Both
              text="card.title"
              secondClass="text-night-muted print:text-ink-muted"
            />
          </p>
          <p className={`${bigType} mt-6 print:mt-2 print:text-4xl`}>
            <bdi>{name}</bdi>
          </p>
        </div>
      </NightPanel>
      {facts ? (
        <p className="mt-6 print:mt-3">
          <Both text="card.updated" date={facts.updated_at} />
        </p>
      ) : null}
      <dl className="mt-4">
        {FIELDS.map((field) => {
          const written = facts?.[field]?.trim();
          return (
            <Row key={field} label={`profile.fields.${field}`}>
              {written ? (
                <p
                  dir="auto"
                  className={`whitespace-pre-line break-words text-left rtl:text-right ${
                    field === "allergies" ? "text-2xl font-medium" : ""
                  }`}
                >
                  {written}
                </p>
              ) : (
                <NotRecorded />
              )}
            </Row>
          );
        })}
        <Row label="card.visits">
          {visits.length ? (
            <ul className="flex flex-col gap-4 print:gap-2">
              {visits.map((visit) => (
                <li key={`${visit.starts_at} ${visit.doctor_name}`}>
                  <p>
                    <bdi className="font-medium">{visit.doctor_name}</bdi>
                  </p>
                  <p>
                    <bdi>{visit.specialty}</bdi>
                  </p>
                  <p className="text-sm">
                    <Both text="card.date" date={visit.starts_at} />
                  </p>
                </li>
              ))}
            </ul>
          ) : (
            <NotRecorded />
          )}
        </Row>
      </dl>
      <p className="mt-6 max-w-prose text-sm print:mt-3 print:max-w-none">
        <Both text="card.note" />
      </p>
    </article>
  );
}
