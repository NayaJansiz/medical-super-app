import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import type { Appointment, Profile } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import Button, { buttonClass } from "../components/Button";
import NightPanel, { bigType } from "../components/NightPanel";
import PageHeader from "../components/PageHeader";
import { ErrorState, Skeleton } from "../components/states";
import type { Language } from "../i18n";
import { dateIn } from "../i18n/format";
import { useVisits } from "../visits";

// Allergies first: the most urgent thing for someone who does not know you.
const FIELDS = [
  "allergies",
  "medical_history",
  "medication_history",
  "surgeries",
] as const;

const VISITS_SHOWN = 5;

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

function Card({
  name,
  profile,
  visits,
}: {
  name: string;
  profile: Profile | null;
  visits: Appointment[];
}) {
  // The server sends the oldest first.
  const done = visits
    .filter((visit) => visit.status === "completed")
    .reverse()
    .slice(0, VISITS_SHOWN);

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
      {profile ? (
        <p className="mt-6 print:mt-3">
          <Both text="card.updated" date={profile.updated_at} />
        </p>
      ) : null}
      <dl className="mt-4">
        {FIELDS.map((field) => {
          const written = profile?.[field]?.trim();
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
          {done.length ? (
            <ul className="flex flex-col gap-4 print:gap-2">
              {done.map((visit) => (
                <li key={visit.id}>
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

export default function HealthCardPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const visits = useVisits();
  // Someone may act on this, so it is never shown from an old copy.
  const profile = useQuery({
    queryKey: queryKeys.card,
    queryFn: api.getMyProfile,
    gcTime: 0,
  });
  if (!user) return null;

  // Half a card could be read as "nothing to know", so it is all or an error.
  const error = profile.error ?? visits.error;
  const retry = () => {
    void profile.refetch();
    void visits.refetch();
  };

  return (
    <>
      <div className="print:hidden">
        <PageHeader title={t("card.title")} intro={t("card.intro")} />
      </div>
      {error ? <ErrorState error={error} onRetry={retry} /> : null}
      {!error && (profile.isPending || visits.isPending) ? (
        <Skeleton lines={4} />
      ) : null}
      {!error && profile.isSuccess && visits.isSuccess ? (
        <>
          <div className="mb-8 flex flex-wrap gap-3 print:hidden">
            <Button onClick={() => window.print()}>{t("card.print")}</Button>
            <Link to="/profile" className={buttonClass("plain")}>
              {t("card.edit")}
            </Link>
          </div>
          <Card
            name={user.full_name}
            profile={profile.data}
            visits={visits.data}
          />
        </>
      ) : null}
    </>
  );
}
