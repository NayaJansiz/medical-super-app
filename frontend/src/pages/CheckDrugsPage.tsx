import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import type { Drug, Finding, InteractionResult } from "../api/types";
import Button from "../components/Button";
import { DrugName, DrugResults, useDrugSearch } from "../components/DrugSearch";
import NightPanel, { bigType } from "../components/NightPanel";
import Notice from "../components/Notice";
import UnverifiedBadge from "../components/UnverifiedBadge";
import { usePageTitle } from "../components/usePageTitle";
import { useFormat } from "../i18n/format";

// The server's limits.
const MIN_DRUGS = 2;
const MAX_DRUGS = 10;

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

/** The words say how bad it is; the red only helps them. */
function Problem({
  finding,
  label,
  serious,
  children,
}: {
  finding: Finding;
  label: string;
  serious: boolean;
  children: ReactNode;
}) {
  return (
    <li className="py-6">
      <p className="text-2xl font-medium tracking-tight rtl:tracking-normal">
        <Pair finding={finding} />
      </p>
      <p
        className={`mb-2 mt-1 text-lg font-medium ${serious ? "text-rose-700" : ""}`}
      >
        {label}
      </p>
      <div className="max-w-prose">{children}</div>
    </li>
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
    <section className="mt-10">
      <h2
        ref={heading}
        tabIndex={-1}
        className="mb-3 max-w-2xl text-3xl font-medium leading-tight tracking-tight outline-none sm:text-4xl rtl:leading-relaxed rtl:tracking-normal"
      >
        {found.length + doubled.length > 0
          ? t("check.found")
          : t("check.nothing")}
      </h2>
      {result.verification_status !== "verified" ? <UnverifiedBadge /> : null}
      <ul className="mt-3 divide-y divide-line">
        {doubled.map((item) => (
          <Problem
            key={`${item.drug_a.id}${item.drug_b.id}`}
            finding={item}
            serious
            label={t("check.sameIngredient")}
          >
            <p>{t("check.sameIngredientHint")}</p>
          </Problem>
        ))}
        {found.map((item) => (
          <Problem
            key={`${item.drug_a.id}${item.drug_b.id}`}
            finding={item}
            serious={item.severity === "severe"}
            label={t(`check.severity.${item.severity}`)}
          >
            <p dir="auto" className="text-start">
              {item.description}
            </p>
            <p className="mt-1 text-sm text-ink-muted">
              {t("drugs.source")}: <bdi>{item.source}</bdi>
            </p>
          </Problem>
        ))}
      </ul>
      {nothing.length > 0 ? (
        <div className="border-t border-line py-6">
          <h3 className="text-lg font-medium">{t("check.unknown")}</h3>
          <p>{t("check.unknownHint")}</p>
          <ul className="mt-3 text-ink-muted">
            {nothing.map((item) => (
              <li key={`${item.drug_a.id}${item.drug_b.id}`}>
                <Pair finding={item} />
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <p className="border-t border-line pt-6 text-lg font-medium">
        {t("check.ask")}
      </p>
    </section>
  );
}

export default function CheckDrugsPage() {
  const { t } = useTranslation();
  usePageTitle(t("check.title"));
  const format = useFormat();
  const start = useLocation().state as { drug?: Drug } | null;
  const [chosen, setChosen] = useState<Drug[]>(start?.drug ? [start.drug] : []);
  const check = useMutation({ mutationFn: api.checkDrugs });

  // An old answer must never stand next to a new list.
  const change = (drugs: Drug[]) => {
    setChosen(drugs);
    check.reset();
  };
  const { field, text, searching } = useDrugSearch();
  const full = chosen.length >= MAX_DRUGS;

  return (
    <>
      <NightPanel compact={chosen.length > 0}>
        <div className="relative">
          <h1 className={chosen.length > 0 ? "text-night-muted" : bigType}>
            {t("check.heading")}
          </h1>
          <ul aria-label={t("check.chosen")} className="mt-3">
            {chosen.map((drug) => (
              <li
                key={drug.id}
                className="flex items-center justify-between gap-4 py-1"
              >
                <bdi className="min-w-0 break-words rounded-lg bg-night pe-2 text-2xl font-medium tracking-tight sm:text-5xl">
                  {drug.brand}
                </bdi>
                <button
                  type="button"
                  aria-label={t("check.removeName", { name: drug.brand })}
                  onClick={() =>
                    change(chosen.filter((item) => item.id !== drug.id))
                  }
                  className="min-h-11 shrink-0 rounded-xl bg-night px-3 text-night-muted hover:text-white"
                >
                  {t("check.remove")}
                </button>
              </li>
            ))}
          </ul>
        </div>
        {chosen.length > 0 ? (
          <div className="relative flex flex-wrap items-center gap-4">
            <Button
              variant="light"
              disabled={chosen.length < MIN_DRUGS || check.isPending}
              onClick={() => check.mutate(chosen.map((drug) => drug.id))}
            >
              {check.isPending ? t("check.checking") : t("check.check")}
            </Button>
            {chosen.length < MIN_DRUGS ? <p>{t("check.oneMore")}</p> : null}
          </div>
        ) : (
          <p className="relative text-lg">{t("check.start")}</p>
        )}
      </NightPanel>

      {check.error ? (
        <div className="mt-6">
          <Notice tone="error">{t(errorKey(check.error))}</Notice>
        </div>
      ) : null}
      {check.data ? <Result result={check.data} /> : null}

      <section className="mt-10">
        <h2 className="mb-4 text-xl font-medium">{t("check.add")}</h2>
        {full ? (
          <p>{t("check.full", { shown: format.number(MAX_DRUGS) })}</p>
        ) : (
          <>
            <div className="max-w-xl">{field}</div>
            <div className="mt-3">
              {searching ? (
                <DrugResults text={text}>
                  {(drug) => {
                    const added = chosen.some((item) => item.id === drug.id);
                    return (
                      <div className="flex items-center justify-between gap-4 py-5">
                        <div className="min-w-0">
                          <DrugName drug={drug} />
                        </div>
                        <Button
                          variant="plain"
                          className="shrink-0"
                          disabled={added}
                          aria-label={t(
                            added ? "check.addedName" : "check.addName",
                            { name: drug.brand },
                          )}
                          onClick={() => change([...chosen, drug])}
                        >
                          {added ? t("check.added") : t("check.addOne")}
                        </Button>
                      </div>
                    );
                  }}
                </DrugResults>
              ) : null}
            </div>
          </>
        )}
      </section>
    </>
  );
}
