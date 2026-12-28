import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import type { ReceivedConsent } from "../api/types";
import PageHeader from "../components/PageHeader";
import ReadingRow from "../components/ReadingRow";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useFormat } from "../i18n/format";

// One patient can give both a read and an edit consent: show each patient
// once, with the later end date.
function onePerPatient(consents: ReceivedConsent[]): ReceivedConsent[] {
  const byPatient = new Map<string, ReceivedConsent>();
  for (const consent of consents) {
    const known = byPatient.get(consent.patient_id);
    if (!known || new Date(consent.expires_at) > new Date(known.expires_at)) {
      byPatient.set(consent.patient_id, consent);
    }
  }
  return [...byPatient.values()];
}

function OpenPatient({ id, name }: { id: string; name: string | null }) {
  const { t } = useTranslation();
  return (
    <Link
      to={`/patients/${id}`}
      className="font-medium underline underline-offset-4"
    >
      <bdi>{name ?? t("visits.unknownPatient")}</bdi>
    </Link>
  );
}

export default function PatientsPage() {
  const { t } = useTranslation();
  const format = useFormat();
  const attention = useQuery({
    queryKey: queryKeys.attention,
    queryFn: api.listAttention,
  });
  const sharing = useQuery({
    queryKey: queryKeys.receivedConsents,
    queryFn: api.listReceivedConsents,
  });

  return (
    <>
      <PageHeader title={t("patients.title")} intro={t("patients.intro")} />
      <h2 className="text-xl font-medium">{t("patients.attention")}</h2>
      <p className="mb-4 mt-1 max-w-prose text-sm text-ink-muted">
        {t("patients.attentionHint")} {t("readings.note")}
      </p>
      {attention.isPending ? <Skeleton /> : null}
      {attention.error ? (
        <ErrorState
          error={attention.error}
          onRetry={() => void attention.refetch()}
        />
      ) : null}
      {attention.data?.length === 0 ? (
        <EmptyState title={t("patients.none")} />
      ) : null}
      <ul className="divide-y divide-line border-line">
        {attention.data?.map((patient) => (
          <li key={patient.patient_id} className="py-6">
            <p className="text-xl">
              <OpenPatient
                id={patient.patient_id}
                name={patient.patient_name}
              />
            </p>
            <ul>
              {patient.readings.map((reading) => (
                <ReadingRow key={reading.id} reading={reading} />
              ))}
            </ul>
          </li>
        ))}
      </ul>

      <h2 className="mt-12 text-xl font-medium">{t("patients.all")}</h2>
      <div className="mt-4">
        {sharing.isPending ? <Skeleton /> : null}
        {sharing.error ? (
          <ErrorState
            error={sharing.error}
            onRetry={() => void sharing.refetch()}
          />
        ) : null}
        {sharing.data?.length === 0 ? (
          <EmptyState title={t("patients.allNone")} />
        ) : null}
        <ul className="divide-y divide-line">
          {onePerPatient(sharing.data ?? []).map((consent) => (
            <li key={consent.patient_id} className="py-4">
              <OpenPatient
                id={consent.patient_id}
                name={consent.patient_name}
              />
              <p className="text-sm text-ink-muted">
                {t("patients.until", {
                  date: format.date(consent.expires_at),
                })}
              </p>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
