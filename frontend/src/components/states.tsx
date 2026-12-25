import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { errorKey } from "../api/errors";
import Button from "./Button";
import Notice from "./Notice";

/** Grey lines that hold the space while something loads. */
export function Skeleton({ lines = 3 }: { lines?: number }) {
  const { t } = useTranslation();
  return (
    <div role="status" className="flex flex-col gap-4">
      <span className="sr-only">{t("common.loading")}</span>
      {Array.from({ length: lines }, (_, index) => (
        <span
          key={index}
          aria-hidden="true"
          className="h-12 animate-pulse rounded-lg bg-slate-200"
        />
      ))}
    </div>
  );
}

export function ErrorState({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry: () => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col items-start gap-4">
      <Notice tone="error">{t(errorKey(error))}</Notice>
      <Button variant="plain" onClick={onRetry}>
        {t("common.retry")}
      </Button>
    </div>
  );
}

/** Says why there is nothing here and, when possible, what to do next. */
export function EmptyState({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="rounded-lg border border-dashed border-slate-400 px-5 py-6">
      <p className="font-medium text-slate-900">{title}</p>
      {children ? (
        <div className="mt-1 text-sm text-slate-700">{children}</div>
      ) : null}
    </div>
  );
}
