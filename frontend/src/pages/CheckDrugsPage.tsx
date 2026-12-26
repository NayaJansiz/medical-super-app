import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import type { Drug, Finding, InteractionResult } from "../api/types";
import Button from "../components/Button";
import DrugSearch, { DrugDetails } from "../components/DrugSearch";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import UnverifiedBadge from "../components/UnverifiedBadge";
import { useFormat } from "../i18n/format";

// The server's limits.
const MIN_DRUGS = 2;
const MAX_DRUGS = 10;

// The words carry the meaning, not the colour.
const TONES: Record<Finding["severity"], string> = {
  severe: "border-rose-800 bg-rose-800 text-white",
  moderate: "border-amber-800 bg-amber-50 text-amber-950",
  minor: "border-edge bg-sand text-ink",
  none: "border-edge bg-paper text-ink",
};

const sameIngredient = ({ drug_a: a, drug_b: b }: Finding) =>
  a.active_ingredient.toLowerCase() === b.active_ingredient.toLowerCase();

function Pair({ finding }: { finding: Finding }) {
  const { t } = useTranslation();
  return (
    <>
      <bdi>{finding.drug_a.brand}</bdi> {t("check.with")}{" "}
      <bdi>{finding.drug_b.brand}</bdi>
    </>
  );
}

function Result({ result }: { result: InteractionResult }) {
  const { t } = useTranslation();
  const heading = useRef<HTMLHeadingElement>(null);
  // The result appears below the button: take the reader there.
  useEffect(() => heading.current?.focus(), [result]);

  // Two brands of one medicine is a double dose, but there is no rule for it,
  // so the server reports that it found nothing.
  const doubled = result.findings.filter(sameIngredient);
  const found = result.findings.filter((item) => item.severity !== "none");
  const nothing = result.findings.filter(
    (item) => item.severity === "none" && !sameIngredient(item),
  );

  return (
    <section className="mt-10 max-w-2xl">
      <h2
        ref={heading}
        tabIndex={-1}
        className="mb-2 text-2xl font-medium outline-none"
      >
        {found.length + doubled.length > 0
          ? t("check.found")
          : t("check.nothing")}
      </h2>
      {result.verification_status !== "verified" ? <UnverifiedBadge /> : null}
      <ul className="mt-5 flex flex-col gap-3">
        {doubled.map((item) => (
          <li
            key={`${item.drug_a.id}${item.drug_b.id}`}
            className={`rounded-xl border p-4 ${TONES.severe}`}
          >
            <p className="font-medium">{t("check.sameIngredient")}</p>
            <p className="mt-1">
              <Pair finding={item} />
            </p>
            <p className="mt-1 text-sm">{t("check.sameIngredientHint")}</p>
          </li>
        ))}
        {found.map((item) => (
          <li
            key={`${item.drug_a.id}${item.drug_b.id}`}
            className={`rounded-xl border p-4 ${TONES[item.severity]}`}
          >
            <p className="font-medium">
              {t(`check.severity.${item.severity}`)}
            </p>
            <p className="mt-1">
              <Pair finding={item} />
            </p>
            <p dir="auto" className="mt-1 text-start text-sm">
              {item.description}
            </p>
            <p className="mt-1 text-sm">
              {t("drugs.source")}: <bdi>{item.source}</bdi>
            </p>
          </li>
        ))}
      </ul>
      {nothing.length > 0 ? (
        <div className="mt-6">
          <h3 className="font-medium">{t("check.unknown")}</h3>
          <p>{t("check.unknownHint")}</p>
          <ul className="mt-2 list-disc ps-5 text-ink-muted">
            {nothing.map((item) => (
              <li key={`${item.drug_a.id}${item.drug_b.id}`}>
                <Pair finding={item} />
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <p className="mt-6 font-medium">{t("check.ask")}</p>
    </section>
  );
}

export default function CheckDrugsPage() {
  const { t } = useTranslation();
  const format = useFormat();
  const start = useLocation().state as { drug?: Drug } | null;
  const [chosen, setChosen] = useState<Drug[]>(start?.drug ? [start.drug] : []);
  const check = useMutation({ mutationFn: api.checkDrugs });

  // An old answer must never stand next to a new list.
  const change = (drugs: Drug[]) => {
    setChosen(drugs);
    check.reset();
  };
  const full = chosen.length >= MAX_DRUGS;

  return (
    <>
      <PageHeader title={t("check.title")} intro={t("check.intro")} />

      <section className="mb-10 max-w-2xl" aria-live="polite">
        <h2 className="text-lg font-medium">{t("check.chosen")}</h2>
        {chosen.length === 0 ? (
          <p className="text-ink-muted">{t("check.noneChosen")}</p>
        ) : null}
        <ul className="divide-y divide-line">
          {chosen.map((drug) => (
            <li
              key={drug.id}
              className="flex items-center justify-between gap-4 py-3"
            >
              <span>
                <bdi className="font-medium">{drug.brand}</bdi>
                <span className="block text-sm text-ink-muted">
                  <DrugDetails
                    parts={[drug.active_ingredient, drug.strength]}
                  />
                </span>
              </span>
              <Button
                variant="plain"
                aria-label={t("check.removeName", { name: drug.brand })}
                onClick={() =>
                  change(chosen.filter((item) => item.id !== drug.id))
                }
              >
                {t("check.remove")}
              </Button>
            </li>
          ))}
        </ul>
        <Button
          className="mt-4"
          disabled={chosen.length < MIN_DRUGS || check.isPending}
          onClick={() => check.mutate(chosen.map((drug) => drug.id))}
        >
          {check.isPending ? t("check.checking") : t("check.check")}
        </Button>
        {check.error ? (
          <div className="mt-4">
            <Notice tone="error">{t(errorKey(check.error))}</Notice>
          </div>
        ) : null}
        {check.data ? <Result result={check.data} /> : null}
      </section>

      <h2 className="mb-3 text-lg font-medium">{t("check.add")}</h2>
      {full ? (
        <p className="mb-3">
          {t("check.full", { shown: format.number(MAX_DRUGS) })}
        </p>
      ) : null}
      <DrugSearch>
        {(drug) => {
          const added = chosen.some((item) => item.id === drug.id);
          return (
            <div className="flex items-center justify-between gap-4 py-3">
              <span>
                <bdi className="font-medium">{drug.brand}</bdi>
                <span className="block text-sm text-ink-muted">
                  <DrugDetails
                    parts={[drug.active_ingredient, drug.strength, drug.form]}
                  />
                </span>
              </span>
              <Button
                variant="plain"
                disabled={added || full}
                aria-label={t(added ? "check.addedName" : "check.addName", {
                  name: drug.brand,
                })}
                onClick={() => change([...chosen, drug])}
              >
                {added ? t("check.added") : t("check.addOne")}
              </Button>
            </div>
          );
        }}
      </DrugSearch>
    </>
  );
}
