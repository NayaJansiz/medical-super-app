import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import { ApiError } from "../api/types";
import Notice from "./Notice";

/** The patient decides if the assistant may use their own record. */
export default function RecordChoice() {
  const { t } = useTranslation();
  const id = useId();
  const queryClient = useQueryClient();
  const access = useQuery({
    queryKey: queryKeys.assistantRecord,
    queryFn: api.recordAccess,
  });
  const change = useMutation({
    mutationFn: api.setRecordAccess,
    onSuccess: (allowed) =>
      queryClient.setQueryData(queryKeys.assistantRecord, allowed),
  });
  // Without an answer from the server there is nothing true to show.
  if (access.data === undefined) return null;
  const on = access.data;
  const noProfile =
    change.error instanceof ApiError &&
    change.error.code === "PROFILE_REQUIRED";

  return (
    <section className="border-b border-line py-6">
      <div className="flex items-center justify-between gap-6">
        <h2
          id={id}
          className="text-xl font-medium tracking-tight rtl:tracking-normal"
        >
          {t("assistant.record.title")}
        </h2>
        <button
          type="button"
          role="switch"
          aria-checked={on}
          aria-labelledby={id}
          aria-describedby={`${id}-about`}
          disabled={change.isPending}
          onClick={() => change.mutate(!on)}
          className={`flex h-8 w-14 shrink-0 items-center rounded-full border p-1 ${
            on
              ? "justify-end border-accent bg-accent"
              : "justify-start border-edge bg-paper"
          }`}
        >
          <span
            className={`h-5 w-5 rounded-full ${on ? "bg-white" : "bg-edge"}`}
          />
        </button>
      </div>
      <p id={`${id}-about`} className="mt-2 max-w-prose text-ink-muted">
        {t("assistant.record.about")}
      </p>
      {change.error ? (
        <div className="mt-4">
          <Notice tone="error">
            <p>
              {t(
                errorKey(change.error, {
                  PROFILE_REQUIRED: "assistant.record.noProfile",
                }),
              )}
            </p>
            {noProfile ? (
              <Link to="/profile" className="mt-1 inline-block py-2 underline">
                {t("assistant.record.openProfile")}
              </Link>
            ) : null}
          </Notice>
        </div>
      ) : null}
    </section>
  );
}
