import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import { ApiError, type Drug } from "../api/types";
import { buttonClass } from "../components/Button";
import { DrugDetails } from "../components/DrugSearch";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import UnverifiedBadge from "../components/UnverifiedBadge";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="py-5">
      <h2 className="text-lg font-medium">{title}</h2>
      <div className="mt-1 max-w-prose">{children}</div>
    </section>
  );
}

/** Text from the data, which can be in either language. */
function DataText({ text }: { text: string | null }) {
  const { t } = useTranslation();
  if (!text) return <p className="text-ink-muted">{t("drugs.noData")}</p>;
  return (
    <p dir="auto" className="whitespace-pre-line text-start">
      {text}
    </p>
  );
}

function Dose({ drug }: { drug: Drug }) {
  const { t } = useTranslation();
  // The server sends a dose only when a named person has verified it.
  if (drug.dose_guidance) return <DataText text={drug.dose_guidance} />;
  return (
    <p>{t(drug.dose_guidance_note ? "drugs.doseHidden" : "drugs.noDose")}</p>
  );
}

function Alternatives({ drug }: { drug: Drug }) {
  const { t } = useTranslation();
  const list = useQuery({
    queryKey: queryKeys.drugAlternatives(drug.id),
    queryFn: () => api.listAlternatives(drug.id),
  });
  if (list.isPending) return <Skeleton lines={2} />;
  if (list.error) {
    return (
      <ErrorState error={list.error} onRetry={() => void list.refetch()} />
    );
  }
  if (list.data.length === 0) return <p>{t("drugs.noAlternatives")}</p>;
  return (
    <>
      <p>{t("drugs.alternativesHint")}</p>
      <ul className="mt-2 divide-y divide-line">
        {list.data.map((other) => (
          <li key={other.id} className="py-1">
            <Link
              to={`/drugs/${other.id}`}
              className="block py-2.5 underline underline-offset-4"
            >
              <DrugDetails parts={[other.brand, other.strength, other.form]} />
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}

function Details({ drug }: { drug: Drug }) {
  const { t } = useTranslation();
  return (
    <>
      <PageHeader title={drug.brand} />
      <p className="-mt-5 mb-3 text-lg">
        <DrugDetails
          parts={[drug.active_ingredient, drug.strength, drug.form]}
        />
      </p>
      {drug.verification_status !== "verified" ? <UnverifiedBadge /> : null}
      <p className="mt-6">
        <Link
          to="/drugs/check"
          state={{ drug }}
          className={buttonClass("primary")}
        >
          {t("drugs.checkThis")}
        </Link>
      </p>
      <div className="mt-4 divide-y divide-line">
        <Section title={t("drugs.indications")}>
          <DataText text={drug.indications} />
        </Section>
        <Section title={t("drugs.contraindications")}>
          <DataText text={drug.contraindications} />
        </Section>
        <Section title={t("drugs.dose")}>
          <Dose drug={drug} />
        </Section>
        <Section title={t("drugs.alternatives")}>
          <Alternatives drug={drug} />
        </Section>
        <Section title={t("drugs.source")}>
          <DataText text={drug.source} />
          <p className="mt-2 text-sm text-ink-muted">{t("drugs.notice")}</p>
        </Section>
      </div>
    </>
  );
}

export default function DrugPage() {
  const { t } = useTranslation();
  const { id = "" } = useParams();
  const query = useQuery({
    queryKey: queryKeys.drug(id),
    queryFn: () => api.getDrug(id),
  });
  // 400: the address holds something that is not an id at all.
  const missing =
    query.error instanceof ApiError && [400, 404].includes(query.error.status);

  return (
    <>
      <p className="mb-6">
        <Link
          to="/drugs"
          className="inline-flex min-h-11 items-center underline underline-offset-4"
        >
          {t("drugs.back")}
        </Link>
      </p>
      {query.isPending ? <Skeleton lines={4} /> : null}
      {missing ? (
        <>
          <PageHeader title={t("drugs.title")} />
          <EmptyState
            title={t(errorKey(query.error, { 400: "errors.NOT_FOUND" }))}
          />
        </>
      ) : null}
      {query.error && !missing ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : null}
      {query.data ? <Details key={query.data.id} drug={query.data} /> : null}
    </>
  );
}
