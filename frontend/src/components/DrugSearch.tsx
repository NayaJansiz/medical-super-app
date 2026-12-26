import { useInfiniteQuery } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import type { Drug } from "../api/types";
import Button from "./Button";
import FormField from "./FormField";
import { EmptyState, ErrorState, Skeleton } from "./states";

const MIN_LETTERS = 2;
const MAX_LETTERS = 100;
const TYPING_PAUSE_MS = 300;

/** "ingredient, strength, form". Each part can be in another direction. */
export function DrugDetails({ parts }: { parts: string[] }) {
  const { t } = useTranslation();
  return (
    <>
      {parts.map((part, index) => (
        <span key={index}>
          {index > 0 ? t("common.comma") : null}
          <bdi>{part}</bdi>
        </span>
      ))}
    </>
  );
}

/** One medicine in a list: its name in large type, then what it is. */
export function DrugName({ drug }: { drug: Drug }) {
  return (
    <>
      <span className="block text-2xl font-medium tracking-tight rtl:tracking-normal">
        <bdi>{drug.brand}</bdi>
      </span>
      <span className="block text-ink-muted">
        <DrugDetails
          parts={[drug.active_ingredient, drug.strength, drug.form]}
        />
      </span>
    </>
  );
}

/** A box to type in, and what it finds. The page places the two. */
export function useDrugSearch(initial = "", onSearch?: (text: string) => void) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState(initial);
  const [text, setText] = useState(initial.trim());

  // Ask the server when the typing pauses, not for every letter.
  useEffect(() => {
    const timer = setTimeout(() => setText(typed.trim()), TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
  }, [typed]);

  const field = (
    <FormField
      label={t("drugs.search")}
      type="search"
      dir="auto"
      autoComplete="off"
      maxLength={MAX_LETTERS}
      value={typed}
      onChange={(event) => {
        setTyped(event.target.value);
        onSearch?.(event.target.value);
      }}
    />
  );
  return { field, text, searching: text.length >= MIN_LETTERS };
}

export function DrugResults({
  text,
  children,
}: {
  text: string;
  children: (drug: Drug) => ReactNode;
}) {
  const { t } = useTranslation();
  const search = useInfiniteQuery({
    queryKey: queryKeys.drugs(text),
    queryFn: ({ pageParam }) => api.searchDrugs(text, pageParam),
    initialPageParam: 0,
    getNextPageParam: (last, pages) =>
      last.length < api.DRUGS_PAGE ? undefined : pages.length * api.DRUGS_PAGE,
  });
  const drugs = search.data?.pages.flat() ?? [];

  if (search.isPending) return <Skeleton lines={3} />;
  if (search.error) {
    return (
      <ErrorState error={search.error} onRetry={() => void search.refetch()} />
    );
  }
  if (drugs.length === 0) {
    return (
      <EmptyState title={t("drugs.none", { text })}>
        {t("drugs.noneHint")}
      </EmptyState>
    );
  }
  return (
    <>
      <ul className="divide-y divide-line">
        {drugs.map((drug) => (
          <li key={drug.id}>{children(drug)}</li>
        ))}
      </ul>
      {search.hasNextPage ? (
        <Button
          variant="plain"
          className="mt-4"
          disabled={search.isFetchingNextPage}
          onClick={() => void search.fetchNextPage()}
        >
          {t("drugs.more")}
        </Button>
      ) : null}
    </>
  );
}
