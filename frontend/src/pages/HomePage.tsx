import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import { useAuth } from "../auth/AuthContext";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useFormat } from "../i18n/format";

const linkClass =
  "inline-flex min-h-11 items-center font-medium text-brand-700 underline underline-offset-4 hover:decoration-2";

/** The question a patient cares about most: who can open my record today? */
function SharingSummary() {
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

  // One doctor can hold both a read and an edit consent: count people.
  const active = list.data.filter((consent) => consent.status === "active");
  const doctors = new Set(active.map((consent) => consent.grantee_user_id));

  return (
    <section className="rounded-lg bg-brand-100 px-5 py-6 sm:px-8 sm:py-8">
      <p className="text-2xl font-semibold leading-snug text-brand-900">
        {t("home.sharing", {
          count: doctors.size,
          shown: format.number(doctors.size),
        })}
      </p>
      <Link to="/consents" className={`${linkClass} mt-2`}>
        {t("home.sharingLink")}
      </Link>
    </section>
  );
}

function PatientHome() {
  const { t } = useTranslation();
  return (
    <>
      <SharingSummary />
      <section className="mt-10">
        <h2 className="text-xl font-semibold text-slate-950">
          {t("profile.title")}
        </h2>
        <p className="mt-1 max-w-prose text-slate-700">{t("profile.intro")}</p>
        <Link to="/profile" className={linkClass}>
          {t("home.profileLink")}
        </Link>
      </section>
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
