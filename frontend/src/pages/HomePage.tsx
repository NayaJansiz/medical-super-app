import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import type { Consent } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { buttonClass } from "../components/Button";
import NextVisit from "../components/NextVisit";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useFormat } from "../i18n/format";
import { useOfflineCopy } from "../useOfflineCopy";
import { splitVisits } from "../visits";
import DoctorHome from "./DoctorHome";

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

function Readings() {
  const { t } = useTranslation();
  return (
    <section className="border-line md:border-s md:ps-10">
      <h2 className="text-lg font-medium">{t("readings.title")}</h2>
      <p className="mb-5 mt-1 text-ink-muted">{t("readings.intro")}</p>
      <Link to="/readings" className={buttonClass("plain")}>
        {t("readings.open")}
      </Link>
    </section>
  );
}

function Medicines() {
  const { t } = useTranslation();
  return (
    <section>
      <h2 className="text-lg font-medium">{t("drugs.title")}</h2>
      <p className="mb-5 mt-1 text-ink-muted">{t("drugs.intro")}</p>
      <Link to="/drugs" className={buttonClass("plain")}>
        {t("drugs.open")}
      </Link>
    </section>
  );
}

function Assistant() {
  const { t } = useTranslation();
  const available = useQuery({
    queryKey: queryKeys.assistant,
    queryFn: api.assistantAvailable,
  });
  // Nothing to show while it is off or unknown: this is an extra, not a need.
  if (!available.data) return null;
  return (
    <section className="mt-10 border-t border-line pt-10">
      <h2 className="text-lg font-medium">{t("assistant.title")}</h2>
      <p className="mb-5 mt-1 text-ink-muted">{t("assistant.intro")}</p>
      <Link to="/assistant" className={buttonClass("plain")}>
        {t("assistant.open")}
      </Link>
    </section>
  );
}

function PatientHome() {
  const { t } = useTranslation();
  useOfflineCopy();
  return (
    <>
      <NextVisit
        pick={(all, now) => splitVisits(all, now).upcoming[0]}
        action={(next) => (
          <Link
            to={next ? "/visits" : "/visits/new"}
            className={buttonClass("light")}
          >
            {next ? t("home.seeVisits") : t("visits.book")}
          </Link>
        )}
      />
      <div className="mt-10 grid gap-10 md:grid-cols-2 md:gap-0">
        <section className="md:pe-10">
          <Sharing />
        </section>
        <section className="border-line md:border-s md:ps-10">
          <h2 className="text-lg font-medium">{t("card.title")}</h2>
          <p className="mb-5 mt-1 text-ink-muted">{t("card.intro")}</p>
          <Link to="/card" className={buttonClass("plain")}>
            {t("card.open")}
          </Link>
        </section>
      </div>
      <div className="mt-10 grid gap-10 border-t border-line pt-10 md:grid-cols-2 md:gap-0">
        <div className="md:pe-10">
          <Medicines />
        </div>
        <Readings />
      </div>
      <Assistant />
    </>
  );
}

export default function HomePage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  if (!user) return null;
  const pharmacy = user.role === "pharmacist" || user.role === "super_admin";

  return (
    <>
      <PageHeader title={t("home.welcome", { name: user.full_name })} />
      {user.role === "patient" ? <PatientHome /> : null}
      {user.role === "doctor" ? <DoctorHome /> : null}
      {pharmacy ? <Medicines /> : null}
      {user.role !== "patient" && user.role !== "doctor" && !pharmacy ? (
        <EmptyState title={t("home.nothingYet")}>
          {t("home.nothingYetHint", { role: t(`roles.${user.role}`) })}
        </EmptyState>
      ) : null}
    </>
  );
}
