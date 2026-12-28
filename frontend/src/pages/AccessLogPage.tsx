import { useInfiniteQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import Button from "../components/Button";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useFormat } from "../i18n/format";

export default function AccessLogPage() {
  const { t, i18n } = useTranslation();
  const format = useFormat();
  const log = useInfiniteQuery({
    queryKey: queryKeys.accessLog,
    queryFn: ({ pageParam }) => api.listAccessLog(pageParam),
    initialPageParam: 0,
    getNextPageParam: (last, pages) =>
      last.length < api.ACCESS_LOG_PAGE
        ? undefined
        : pages.length * api.ACCESS_LOG_PAGE,
  });
  // A new entry can push an old one onto the next page: show each once.
  const entries = [
    ...new Map(
      (log.data?.pages ?? []).flat().map((entry) => [entry.id, entry]),
    ).values(),
  ];

  // Action names come from the server, so a new one must not break the page.
  const describe = (action: string) => {
    const key = `access.actions.${action.split(".").join("_")}`;
    return i18n.exists(key) ? t(key) : t("access.actions.other");
  };

  // Whoever opens a shared card has no account, so there is no name to show.
  const unnamed = (action: string) =>
    action === "card.open" ? t("access.codeHolder") : t("access.unknown");

  return (
    <>
      <PageHeader title={t("access.title")} intro={t("access.intro")} />
      {log.isPending ? <Skeleton lines={4} /> : null}
      {log.error ? (
        <ErrorState error={log.error} onRetry={() => void log.refetch()} />
      ) : null}
      {log.data && entries.length === 0 ? (
        <EmptyState title={t("access.empty")} />
      ) : null}
      <ul className="divide-y divide-line">
        {entries.map((entry) => (
          <li key={entry.id} className="py-4">
            <p className="font-medium">
              <bdi>{entry.actor_name ?? unnamed(entry.action)}</bdi>
            </p>
            <p>{describe(entry.action)}</p>
            {entry.outcome === "denied" ? (
              <p className="text-sm font-medium text-rose-700">
                {t(
                  entry.action === "card.open"
                    ? "access.codeEnded"
                    : "access.denied",
                )}
              </p>
            ) : null}
            <p className="text-sm text-ink-muted">
              <time dateTime={entry.at}>{format.dateTime(entry.at)}</time>
            </p>
          </li>
        ))}
      </ul>
      {log.hasNextPage ? (
        <Button
          variant="plain"
          className="mt-4"
          disabled={log.isFetchingNextPage}
          onClick={() => void log.fetchNextPage()}
        >
          {t("access.more")}
        </Button>
      ) : null}
    </>
  );
}
