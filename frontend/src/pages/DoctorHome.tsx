import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import { buttonClass } from "../components/Button";
import NextVisit from "../components/NextVisit";
import { ErrorState, Skeleton } from "../components/states";
import { useNow } from "../components/useNow";
import { useFormat } from "../i18n/format";
import { splitDoctorVisits, useVisits } from "../visits";

export default function DoctorHome() {
  const { t } = useTranslation();
  const format = useFormat();
  const now = useNow();
  const visits = useVisits();
  const slots = useQuery({
    queryKey: queryKeys.mySlots,
    queryFn: api.listMySlots,
  });
  const attention = useQuery({
    queryKey: queryKeys.attention,
    queryFn: api.listAttention,
  });
  const waiting = splitDoctorVisits(visits.data ?? [], now).waiting.length;
  const free = (slots.data ?? []).filter((slot) => !slot.is_booked).length;

  return (
    <>
      <NextVisit
        pick={(all, time) => splitDoctorVisits(all, time).upcoming[0]}
        action={() => (
          <Link to="/visits" className={buttonClass("light")}>
            {t("home.seeVisits")}
          </Link>
        )}
      />
      <div className="mt-10 grid gap-10 md:grid-cols-2 md:gap-0">
        <section className="md:pe-10">
          {/* A failed load is already explained in the panel above. */}
          {visits.isPending ? <Skeleton lines={1} /> : null}
          {visits.data ? (
            <>
              <h2 className="mb-5 text-lg font-medium">
                {t("home.waiting", {
                  count: waiting,
                  shown: format.number(waiting),
                })}
              </h2>
              {waiting > 0 ? (
                <Link to="/visits" className={buttonClass("primary")}>
                  {t("home.answer")}
                </Link>
              ) : null}
            </>
          ) : null}
        </section>
        <section className="border-line md:border-s md:ps-10">
          {slots.isPending ? <Skeleton lines={1} /> : null}
          {slots.error ? (
            <ErrorState
              error={slots.error}
              onRetry={() => void slots.refetch()}
            />
          ) : null}
          {slots.data ? (
            <>
              <h2 className="mb-5 text-lg font-medium">
                {t("home.free", { count: free, shown: format.number(free) })}
              </h2>
              <Link to="/times" className={buttonClass("plain")}>
                {t("home.openTimes")}
              </Link>
            </>
          ) : null}
        </section>
      </div>
      <section className="mt-10 border-t border-line pt-10">
        {attention.isPending ? <Skeleton lines={1} /> : null}
        {attention.error ? (
          <ErrorState
            error={attention.error}
            onRetry={() => void attention.refetch()}
          />
        ) : null}
        {attention.data ? (
          <>
            <h2
              className={`mb-5 text-lg font-medium ${attention.data.length ? "text-rose-700" : ""}`}
            >
              {t("home.attention", {
                count: attention.data.length,
                shown: format.number(attention.data.length),
              })}
            </h2>
            <Link to="/patients" className={buttonClass("plain")}>
              {t("patients.open")}
            </Link>
          </>
        ) : null}
      </section>
    </>
  );
}
