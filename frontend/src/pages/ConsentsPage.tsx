import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { ApiError, type Consent, type ConsentScope } from "../api/types";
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

function errorKey(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "NETWORK") return "errors.NETWORK";
    if (error.code === "PROFILE_REQUIRED") return "consents.errors.profile";
    if (error.code === "CONSENT_EXISTS") return "consents.errors.exists";
    if (error.code === "CONSENT_ALREADY_REVOKED")
      return "consents.errors.revoked";
    if (error.code === "VALIDATION_ERROR") return "consents.errors.invalid";
    if (error.status === 404) return "consents.errors.noDoctor";
    if (error.status === 401) return "errors.NOT_AUTHENTICATED";
    if (error.status === 403) return "errors.FORBIDDEN";
    if (error.status === 429) return "errors.RATE_LIMITED";
  }
  return "errors.GENERIC";
}

const inputClass =
  "w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-base text-slate-950 outline-none focus:ring-2 focus:ring-emerald-500";
const errorClass = "rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700";
const plainButton =
  "rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60";

export default function ConsentsPage() {
  const { t, i18n } = useTranslation();
  const [consents, setConsents] = useState<Consent[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [email, setEmail] = useState("");
  const [scope, setScope] = useState<ConsentScope>("records:read");
  const [expires, setExpires] = useState(() => dateValue(30));
  const [formError, setFormError] = useState("");
  const [listError, setListError] = useState("");
  const [granted, setGranted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirmId, setConfirmId] = useState("");

  const load = useCallback(async () => {
    setLoadError("");
    try {
      setConsents(await api.listConsents());
    } catch (error) {
      setLoadError(errorKey(error));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleGrant = async (event: FormEvent) => {
    event.preventDefault();
    setFormError("");
    setGranted(false);
    if (!email.trim() || !expires) {
      setFormError("validation.required");
      return;
    }
    setBusy(true);
    try {
      await api.grantConsent({
        grantee_email: email.trim(),
        scope,
        expires_at: new Date(`${expires}T23:59:59`).toISOString(),
      });
      setEmail("");
      setGranted(true);
      await load();
    } catch (error) {
      setFormError(errorKey(error));
    } finally {
      setBusy(false);
    }
  };

  const handleRevoke = async (id: string) => {
    setListError("");
    setGranted(false);
    setBusy(true);
    try {
      await api.revokeConsent(id);
    } catch (error) {
      setListError(errorKey(error));
    } finally {
      // Reload either way, so the list shows what the server really has.
      await load();
      setConfirmId("");
      setBusy(false);
    }
  };

  const formatDate = (iso: string) =>
    new Date(iso).toLocaleDateString(i18n.language === "ar" ? "ar-SY" : "en-GB");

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
          {granted ? (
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
        {listError ? (
          <p role="alert" className={`mb-3 ${errorClass}`}>
            {t(listError)}
          </p>
        ) : null}
        {loadError ? (
          <div className="mb-3 flex flex-col gap-3">
            <p role="alert" className={errorClass}>
              {t(loadError)}
            </p>
            <button
              type="button"
              onClick={() => void load()}
              className={plainButton}
            >
              {t("profile.retry")}
            </button>
          </div>
        ) : null}
        {consents === null && !loadError ? (
          <p className="text-sm text-slate-600">{t("common.loading")}</p>
        ) : null}
        {consents?.length === 0 ? (
          <p className="text-sm text-slate-600">{t("consents.empty")}</p>
        ) : null}

        <ul className="flex flex-col gap-3">
          {consents?.map((consent) => (
            <li key={consent.id} className="rounded-2xl bg-slate-50 p-4 text-sm">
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
                        onClick={() => void handleRevoke(consent.id)}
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
