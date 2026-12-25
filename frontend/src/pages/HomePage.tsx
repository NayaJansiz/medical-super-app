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
import { useFormat } from "../i18n/format";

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

function PatientHome() {
  const { t } = useTranslation();
  const format = useFormat();
  const list = useQuery({
    queryKey: queryKeys.consents,
    queryFn: api.listConsents,
  });

  if (list.isPending) return <Skeleton lines={5} />;
  if (list.error) {
    return (
      <ErrorState error={list.error} onRetry={() => void list.refetch()} />
    );
  }

  const doctors = doctorsWithAccess(list.data);
  return (
    <>
      <section className="on-night relative flex min-h-96 flex-col justify-between gap-10 overflow-hidden rounded-3xl bg-night p-6 text-white sm:p-10">
        <Heartbeats />
        <h2 className="relative max-w-xl text-4xl [text-wrap:balance] font-medium leading-tight tracking-tight sm:text-5xl sm:leading-[1.1] rtl:leading-relaxed rtl:tracking-normal">
          {t("home.sharing", {
            count: doctors.length,
            shown: format.number(doctors.length),
          })}
        </h2>
        <Link
          to="/consents"
          className={`${buttonClass("light")} relative self-start`}
        >
          {t("home.sharingLink")}
        </Link>
      </section>

      <div className="mt-10 grid gap-10 md:grid-cols-2 md:gap-0">
        <section className="md:pe-10">
          <h2 className="text-lg font-medium">{t("profile.title")}</h2>
          <p className="mb-5 mt-1 text-ink-muted">{t("profile.intro")}</p>
          <Link to="/profile" className={buttonClass("plain")}>
            {t("home.profileLink")}
          </Link>
        </section>
        {doctors.length > 0 ? (
          <section className="border-line md:border-s md:ps-10">
            <h2 className="text-lg font-medium">{t("home.withAccess")}</h2>
            <ul className="divide-y divide-line">
              {doctors.map((consent) => (
                <li key={consent.id} className="py-3">
                  <p className="font-medium">
                    <bdi>
                      {consent.grantee_name ?? t("consents.unknownDoctor")}
                    </bdi>
                  </p>
                  <p className="text-sm text-ink-muted">
                    {t("home.until", { date: format.date(consent.expires_at) })}
                  </p>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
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
