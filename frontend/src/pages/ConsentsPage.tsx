import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { ConsentScope } from "../api/types";
import FormField from "../components/FormField";
import LanguageSwitcher from "../components/LanguageSwitcher";

// The server allows at most 365 days. We send the END of the chosen day,
// so the last day we offer is 364 days from today.
const MAX_DAYS = 364;

// YYYY-MM-DD in the user's local time, for <input type="date">.
function dateValue(daysFromToday: number): string {
  const d = new Date();
  d.setDate(d.getDate() + daysFromToday);
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${month}-${day}`;
}

const ERRORS = {
  PROFILE_REQUIRED: "consents.errors.profile",
  CONSENT_EXISTS: "consents.errors.exists",
  CONSENT_ALREADY_REVOKED: "consents.errors.revoked",
  VALIDATION_ERROR: "consents.errors.invalid",
  404: "consents.errors.noDoctor",
};

const inputClass =
  "w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-base text-slate-950 outline-none focus:ring-2 focus:ring-emerald-500";
const errorClass = "rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700";
const plainButton =
  "rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60";

export default function ConsentsPage() {
  const { t, i18n } = useTranslation();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [scope, setScope] = useState<ConsentScope>("records:read");
  const [expires, setExpires] = useState(() => dateValue(30));
  const [incomplete, setIncomplete] = useState(false);
  const [confirmId, setConfirmId] = useState("");

  const list = useQuery({
    queryKey: queryKeys.consents,
    queryFn: api.listConsents,
  });
  // Reload either way, so the list shows what the server really has.
  const reload = () =>
    queryClient.invalidateQueries({ queryKey: queryKeys.consents });
  const grant = useMutation({
    mutationFn: api.grantConsent,
    onSuccess: () => setEmail(""),
    onSettled: reload,
  });
  const revoke = useMutation({
    mutationFn: api.revokeConsent,
    onSettled: async () => {
      await reload();
      setConfirmId("");
    },
  });
  const consents = list.data;
  const busy = grant.isPending || revoke.isPending;
  const grantError = grant.error ? errorKey(grant.error, ERRORS) : "";
  const formError = incomplete ? "validation.required" : grantError;

  const handleGrant = (event: FormEvent) => {
    event.preventDefault();
    const missing = !email.trim() || !expires;
    setIncomplete(missing);
    if (missing) return;
    grant.mutate({
      grantee_email: email.trim(),
      scope,
      expires_at: new Date(`${expires}T23:59:59`).toISOString(),
    });
  };

  const handleRevoke = (id: string) => {
    grant.reset();
    revoke.mutate(id);
  };

  const formatDate = (iso: string) =>
    new Date(iso).toLocaleDateString(
      i18n.language === "ar" ? "ar-SY" : "en-GB",
    );

  return (
    <main className="flex min-h-screen items-start justify-center px-4 py-8">
      <section className="w-full max-w-xl rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-2 flex items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold text-slate-950">
            {t("consents.title")}
          </h1>
          <LanguageSwitcher />
        </div>
        <Link
          to="/"
          className="text-sm font-medium text-emerald-700 hover:underline"
        >
          {t("profile.back")}
        </Link>

        <form
          onSubmit={handleGrant}
          noValidate
          className="mt-6 flex flex-col gap-4"
        >
          <FormField
            label={t("consents.email")}
            type="email"
            dir="ltr"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
            {t("consents.scope")}
            <select
              value={scope}
              onChange={(e) => setScope(e.target.value as ConsentScope)}
              className={inputClass}
            >
              <option value="records:read">{t("consents.read")}</option>
              <option value="records:write">{t("consents.write")}</option>
            </select>
          </label>
          <FormField
            label={t("consents.expires")}
            type="date"
            min={dateValue(0)}
            max={dateValue(MAX_DAYS)}
            value={expires}
            onChange={(e) => setExpires(e.target.value)}
          />
          {formError ? (
            <p role="alert" className={errorClass}>
              {t(formError)}{" "}
              {formError === "consents.errors.profile" ? (
                <Link to="/profile" className="font-semibold underline">
                  {t("home.profile")}
                </Link>
              ) : null}
            </p>
          ) : null}
          {grant.isSuccess ? (
            <p role="status" className="text-sm text-emerald-700">
              {t("consents.granted")}
            </p>
          ) : null}
          <button
            type="submit"
            disabled={busy}
            className="rounded-xl bg-emerald-600 px-4 py-3 text-base font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
          >
            {t("consents.grant")}
          </button>
        </form>

        <h2 className="mb-3 mt-8 text-lg font-semibold text-slate-950">
          {t("consents.listTitle")}
        </h2>
        {revoke.error ? (
          <p role="alert" className={`mb-3 ${errorClass}`}>
            {t(errorKey(revoke.error))}
          </p>
        ) : null}
        {list.error ? (
          <div className="mb-3 flex flex-col gap-3">
            <p role="alert" className={errorClass}>
              {t(errorKey(list.error))}
            </p>
            <button
              type="button"
              onClick={() => void list.refetch()}
              className={plainButton}
            >
              {t("profile.retry")}
            </button>
          </div>
        ) : null}
        {list.isPending ? (
          <p className="text-sm text-slate-600">{t("common.loading")}</p>
        ) : null}
        {consents?.length === 0 ? (
          <p className="text-sm text-slate-600">{t("consents.empty")}</p>
        ) : null}

        <ul className="flex flex-col gap-3">
          {consents?.map((consent) => (
            <li
              key={consent.id}
              className="rounded-2xl bg-slate-50 p-4 text-sm"
            >
              <div className="flex items-center justify-between gap-3">
                <span className="font-semibold text-slate-950">
                  {consent.grantee_name ?? "—"}
                </span>
                <span
                  className={
                    consent.status === "active"
                      ? "text-emerald-700"
                      : "text-slate-500"
                  }
                >
                  {t(`consents.status.${consent.status}`)}
                </span>
              </div>
              <p className="mt-1 text-slate-600">
                {t(
                  consent.scope === "records:write"
                    ? "consents.write"
                    : "consents.read",
                )}
                {" · "}
                {t("consents.until", { date: formatDate(consent.expires_at) })}
              </p>
              {consent.status === "active" ? (
                <div className="mt-3 flex flex-wrap gap-2">
                  {confirmId === consent.id ? (
                    <>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleRevoke(consent.id)}
                        className="rounded-xl bg-rose-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-60"
                      >
                        {t("consents.confirm")}
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => setConfirmId("")}
                        className={plainButton}
                      >
                        {t("consents.keep")}
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setConfirmId(consent.id)}
                      className={plainButton}
                    >
                      {t("consents.revoke")}
                    </button>
                  )}
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
