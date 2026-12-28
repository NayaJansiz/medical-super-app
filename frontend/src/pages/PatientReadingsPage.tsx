import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import { ApiError } from "../api/types";
import { buttonClass } from "../components/Button";
import PageHeader from "../components/PageHeader";
import ReadingRow from "../components/ReadingRow";
import { EmptyState, ErrorState, Skeleton } from "../components/states";

/** One patient's readings, for a doctor the patient allowed. */
export default function PatientReadingsPage() {
  const { t } = useTranslation();
  const { id = "" } = useParams();
  // Never from an old copy: the patient may have ended the access since.
  const patient = useQuery({
    queryKey: queryKeys.patientReadings(id),
    queryFn: () => api.getPatientReadings(id),
    gcTime: 0,
  });
  const gone =
    patient.error instanceof ApiError && patient.error.status === 404;
  const seen = patient.isSuccess ? patient.data : null;

  return (
    <>
      <PageHeader
        title={
          seen
            ? (seen.patient_name ?? t("visits.unknownPatient"))
            : t("patients.title")
        }
        intro={t("readings.note")}
      />
      {patient.isPending ? <Skeleton /> : null}
      {gone ? <EmptyState title={t("patients.gone")} /> : null}
      {patient.error && !gone ? (
        <ErrorState
          error={patient.error}
          onRetry={() => void patient.refetch()}
        />
      ) : null}
      {seen?.readings.length === 0 ? (
        <EmptyState title={t("patients.empty")} />
      ) : null}
      <ul className="divide-y divide-line">
        {seen?.readings.map((reading) => (
          <ReadingRow key={reading.id} reading={reading} />
        ))}
      </ul>
      <Link to="/patients" className={`${buttonClass("plain")} mt-8`}>
        {t("patients.title")}
      </Link>
    </>
  );
}
