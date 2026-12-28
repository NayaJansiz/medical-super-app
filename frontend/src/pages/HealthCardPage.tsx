import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import { useAuth } from "../auth/AuthContext";
import Button, { buttonClass } from "../components/Button";
import HealthCard from "../components/HealthCard";
import PageHeader from "../components/PageHeader";
import { ErrorState, Skeleton } from "../components/states";
import { useVisits } from "../visits";

const VISITS_SHOWN = 5;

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
            <Link to="/card/share" className={buttonClass("primary")}>
              {t("share.title")}
            </Link>
            <Button variant="plain" onClick={() => window.print()}>
              {t("card.print")}
            </Button>
            <Link to="/profile" className={buttonClass("plain")}>
              {t("card.edit")}
            </Link>
          </div>
          <HealthCard
            name={user.full_name}
            facts={profile.data}
            // The server sends the oldest first.
            visits={visits.data
              .filter((visit) => visit.status === "completed")
              .reverse()
              .slice(0, VISITS_SHOWN)}
          />
        </>
      ) : null}
    </>
  );
}
