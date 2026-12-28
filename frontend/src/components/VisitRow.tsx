import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { Appointment } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { useFormat } from "../i18n/format";
import { buttonClass } from "./Button";

/** The other side of a visit: the doctor for a patient, and the reverse. */
export function VisitWith({
  visit,
}: {
  visit: Pick<Appointment, "doctor_name" | "specialty"> &
    Partial<Pick<Appointment, "patient_name">>;
}) {
  const { t } = useTranslation();
  const { user } = useAuth();
  if (user?.role === "doctor") {
    return <bdi>{visit.patient_name ?? t("visits.unknownPatient")}</bdi>;
  }
  return (
    <>
      <bdi>{visit.doctor_name ?? t("consents.unknownDoctor")}</bdi>
      {t("common.comma")}
      <bdi>{visit.specialty}</bdi>
    </>
  );
}

/** A visit to act on: when, with whom, its status, and what can be done. */
export function VisitRow({
  visit,
  now,
  children,
}: {
  visit: Appointment;
  now: number;
  children?: ReactNode;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const { user } = useAuth();
  return (
    <li className="flex flex-wrap items-end justify-between gap-5 py-6">
      <div>
        <p className="text-2xl font-medium tracking-tight sm:text-3xl rtl:tracking-normal">
          {format.day(visit.starts_at, now)}
          {t("common.comma")}
          {format.time(visit.starts_at)}
        </p>
        <p className="mt-1">
          <VisitWith visit={visit} />
        </p>
        {/* A doctor sees open requests under a heading that says so. */}
        {user?.role === "doctor" && visit.status === "requested" ? null : (
          <p
            className={`text-sm ${visit.status === "confirmed" ? "text-accent" : "text-ink-muted"}`}
          >
            {t(`visits.status.${visit.status}`)}
          </p>
        )}
      </div>
      <div className="flex flex-wrap gap-2">{children}</div>
    </li>
  );
}

export function JoinLink({ visit }: { visit: Appointment }) {
  const { t } = useTranslation();
  if (!visit.jitsi_url) return null;
  return (
    <a
      href={visit.jitsi_url}
      target="_blank"
      rel="noreferrer"
      className={buttonClass("primary")}
    >
      {t("visits.join")}
    </a>
  );
}

/** Visits with nothing left to do. */
export function PastVisits({ visits }: { visits: Appointment[] }) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const format = useFormat();
  if (visits.length === 0) return null;

  const status = (visit: Appointment) => {
    if (visit.status !== "requested") return visit.status;
    // Its time came and the doctor never answered.
    return user?.role === "doctor" ? "missedByYou" : "missed";
  };
  return (
    <>
      <h2 className="mt-10 text-xl font-medium">{t("visits.past")}</h2>
      <ul className="divide-y divide-line">
        {visits.map((visit) => (
          <li key={visit.id} className="py-4">
            <p>
              <VisitWith visit={visit} />
            </p>
            <p className="text-sm text-ink-muted">
              {format.dateTime(visit.starts_at)}
              {t("common.comma")}
              {t(`visits.status.${status(visit)}`)}
            </p>
          </li>
        ))}
      </ul>
    </>
  );
}
