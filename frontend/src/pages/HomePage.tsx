import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import type { Consent } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { buttonClass } from "../components/Button";
import Heartbeats from "../components/Heartbeats";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useNow } from "../components/useNow";
import { useFormat } from "../i18n/format";
import { splitVisits, useVisits } from "../visits";

// One doctor can hold both a read and an edit consent: list people, each with
// the later end date.
function doctorsWithAccess(consents: Consent[]): Consent[] {
  const byDoctor = new Map<string, Consent>();
  for (const consent of consents) {
    if (consent.status !== "active") continue;
    const known = byDoctor.get(consent.grantee_user_id);
    if (!known || new Date(consent.expires_at) > new Date(known.expires_at)) {
      byDoctor.set(consent.grantee_user_id, consent);
    }
  }
  return [...byDoctor.values()];
}

/** The dark panel: the next visit, or the way to book one. */
function NextVisit() {
  const { t } = useTranslation();
  const format = useFormat();
  const now = useNow();
  const visits = useVisits();

  if (visits.error) {
    return (
      <ErrorState error={visits.error} onRetry={() => void visits.refetch()} />
    );
  }
  const next = splitVisits(visits.data ?? [], now).upcoming[0];

  return (
    <section
      aria-busy={visits.isPending}
      className="on-night relative flex min-h-[29rem] flex-col sm:min-h-96 justify-between gap-10 overflow-hidden rounded-3xl bg-night p-6 text-white sm:p-10"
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
                  <bdi>{next.doctor_name ?? t("consents.unknownDoctor")}</bdi>
                </p>
                <p className="text-night-muted">
                  <bdi>{next.specialty}</bdi>
                  {t("common.comma")}
                  {t(`visits.status.${next.status}`)}
                </p>
              </div>
            ) : null}
          </div>
          <div className="relative">
            <Link
              to={next ? "/visits" : "/visits/new"}
              className={buttonClass("light")}
            >
              {next ? t("home.seeVisits") : t("visits.book")}
            </Link>
          </div>
        </>
      )}
    </section>
  );
}

function Sharing() {
  const { t } = useTranslation();
  const format = useFormat();
  const list = useQuery({
    queryKey: queryKeys.consents,
    queryFn: api.listConsents,
  });

  if (list.isPending) return <Skeleton lines={2} />;
  if (list.error) {
    return (
      <ErrorState error={list.error} onRetry={() => void list.refetch()} />
    );
  }
  const doctors = doctorsWithAccess(list.data);
  return (
    <>
      <h2 className="text-lg font-medium">
        {t("home.sharing", {
          count: doctors.length,
          shown: format.number(doctors.length),
        })}
      </h2>
      <ul className="mb-4 mt-1 divide-y divide-line">
        {doctors.map((consent) => (
          <li key={consent.id} className="py-3">
            <p className="font-medium">
              <bdi>{consent.grantee_name ?? t("consents.unknownDoctor")}</bdi>
            </p>
            <p className="text-sm text-ink-muted">
              {t("home.until", { date: format.date(consent.expires_at) })}
            </p>
          </li>
        ))}
      </ul>
      <Link to="/consents" className={buttonClass("plain")}>
        {t("home.sharingLink")}
      </Link>
    </>
  );
}

function PatientHome() {
  const { t } = useTranslation();
  return (
    <>
      <NextVisit />
      <div className="mt-10 grid gap-10 md:grid-cols-2 md:gap-0">
        <section className="md:pe-10">
          <Sharing />
        </section>
        <section className="border-line md:border-s md:ps-10">
          <h2 className="text-lg font-medium">{t("profile.title")}</h2>
          <p className="mb-5 mt-1 text-ink-muted">{t("profile.intro")}</p>
          <Link to="/profile" className={buttonClass("plain")}>
            {t("home.profileLink")}
          </Link>
        </section>
      </div>
    </>
  );
}

export default function HomePage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  if (!user) return null;

  return (
    <>
      <PageHeader title={t("home.welcome", { name: user.full_name })} />
      {user.role === "patient" ? (
        <PatientHome />
      ) : (
        <EmptyState title={t("home.nothingYet")}>
          {t("home.nothingYetHint", { role: t(`roles.${user.role}`) })}
        </EmptyState>
      )}
    </>
  );
}
