import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { ApiError, type ProfileBody } from "../api/types";
import LanguageSwitcher from "../components/LanguageSwitcher";

const FIELDS = [
  "allergies",
  "surgeries",
  "medical_history",
  "medication_history",
] as const;

const MAX_LENGTH = 5000;

type Form = Record<(typeof FIELDS)[number], string>;

const EMPTY: Form = {
  allergies: "",
  surgeries: "",
  medical_history: "",
  medication_history: "",
};

function toForm(profile: ProfileBody): Form {
  return {
    allergies: profile.allergies ?? "",
    surgeries: profile.surgeries ?? "",
    medical_history: profile.medical_history ?? "",
    medication_history: profile.medication_history ?? "",
  };
}

// The server replaces all four fields, so we always send all four.
function toBody(form: Form): ProfileBody {
  return {
    allergies: form.allergies.trim() || null,
    surgeries: form.surgeries.trim() || null,
    medical_history: form.medical_history.trim() || null,
    medication_history: form.medication_history.trim() || null,
  };
}

function errorKey(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "NETWORK") return "errors.NETWORK";
    if (error.status === 401) return "errors.NOT_AUTHENTICATED";
    if (error.status === 403) return "errors.FORBIDDEN";
    if (error.status === 429) return "errors.RATE_LIMITED";
  }
  return "errors.GENERIC";
}

export default function ProfilePage() {
  const { t } = useTranslation();
  const [form, setForm] = useState<Form>(EMPTY);
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");
  const [loadError, setLoadError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setState("loading");
    try {
      setForm(toForm(await api.getMyProfile()));
      setState("ready");
    } catch (error) {
      // 404 means "nothing saved yet": show an empty form.
      if (error instanceof ApiError && error.status === 404) {
        setForm(EMPTY);
        setState("ready");
        return;
      }
      // Any other failure: no form, so empty boxes can't overwrite real data.
      setLoadError(errorKey(error));
      setState("failed");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSaved(false);
    setSaveError("");
    setSaving(true);
    try {
      setForm(toForm(await api.saveMyProfile(toBody(form))));
      setSaved(true);
    } catch (error) {
      // Keep what the user typed so they can try again.
      setSaveError(errorKey(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <main className="flex min-h-screen items-start justify-center px-4 py-8">
      <section className="w-full max-w-xl rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-2 flex items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold text-slate-950">
            {t("profile.title")}
          </h1>
          <LanguageSwitcher />
        </div>
        <Link
          to="/"
          className="text-sm font-medium text-emerald-700 hover:underline"
        >
          {t("profile.back")}
        </Link>

        {state === "loading" ? (
          <p className="mt-6 text-sm text-slate-600">{t("common.loading")}</p>
        ) : null}

        {state === "failed" ? (
          <div className="mt-6">
            <p
              role="alert"
              className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700"
            >
              {t(loadError)}
            </p>
            <button
              type="button"
              onClick={() => void load()}
              className="mt-4 w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-base font-semibold text-slate-700 hover:bg-slate-50"
            >
              {t("profile.retry")}
            </button>
          </div>
        ) : null}

        {state === "ready" ? (
          <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
            {FIELDS.map((name) => (
              <div key={name} className="flex flex-col gap-1">
                <label
                  htmlFor={name}
                  className="text-sm font-medium text-slate-700"
                >
                  {t(`profile.fields.${name}`)}
                </label>
                <textarea
                  id={name}
                  rows={4}
                  dir="auto"
                  maxLength={MAX_LENGTH}
                  disabled={saving}
                  value={form[name]}
                  onChange={(e) => {
                    setSaved(false);
                    setForm({ ...form, [name]: e.target.value });
                  }}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-base text-slate-950 outline-none focus:ring-2 focus:ring-emerald-500 disabled:opacity-60"
                />
                <span dir="ltr" className="self-end text-xs text-slate-500">
                  {form[name].length} / {MAX_LENGTH}
                </span>
              </div>
            ))}

            {saveError ? (
              <p
                role="alert"
                className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700"
              >
                {t(saveError)}
              </p>
            ) : null}
            {saved ? (
              <p
                role="status"
                className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-700"
              >
                {t("profile.saved")}
              </p>
            ) : null}

            <button
              type="submit"
              disabled={saving}
              className="rounded-xl bg-emerald-600 px-4 py-3 text-base font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              {saving ? t("profile.saving") : t("profile.save")}
            </button>
          </form>
        ) : null}
      </section>
    </main>
  );
}
