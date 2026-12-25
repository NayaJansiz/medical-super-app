import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Profile, ProfileBody } from "../api/types";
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

function toForm(profile: Profile | null): Form {
  if (!profile) return EMPTY;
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

function ProfileForm({ initial }: { initial: Form }) {
  const { t } = useTranslation();
  const [form, setForm] = useState(initial);
  const save = useMutation({
    mutationFn: api.saveMyProfile,
    // On failure the boxes keep what was typed, so nothing is lost.
    onSuccess: (profile) => setForm(toForm(profile)),
  });

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate(toBody(form));
  };

  return (
    <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
      {FIELDS.map((name) => (
        <div key={name} className="flex flex-col gap-1">
          <label htmlFor={name} className="text-sm font-medium text-slate-700">
            {t(`profile.fields.${name}`)}
          </label>
          <textarea
            id={name}
            rows={4}
            dir="auto"
            maxLength={MAX_LENGTH}
            disabled={save.isPending}
            value={form[name]}
            onChange={(e) => {
              save.reset();
              setForm({ ...form, [name]: e.target.value });
            }}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-base text-slate-950 outline-none focus:ring-2 focus:ring-emerald-500 disabled:opacity-60"
          />
          <span dir="ltr" className="self-end text-xs text-slate-500">
            {form[name].length} / {MAX_LENGTH}
          </span>
        </div>
      ))}

      {save.error ? (
        <p
          role="alert"
          className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700"
        >
          {t(errorKey(save.error))}
        </p>
      ) : null}
      {save.isSuccess ? (
        <p
          role="status"
          className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-700"
        >
          {t("profile.saved")}
        </p>
      ) : null}

      <button
        type="submit"
        disabled={save.isPending}
        className="rounded-xl bg-emerald-600 px-4 py-3 text-base font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
      >
        {save.isPending ? t("profile.saving") : t("profile.save")}
      </button>
    </form>
  );
}

export default function ProfilePage() {
  const { t } = useTranslation();
  // Saving replaces all four boxes, so never start from an old copy: a doctor
  // may have edited the record since. No cache, and no form until it loads.
  const profile = useQuery({
    queryKey: queryKeys.profile,
    queryFn: api.getMyProfile,
    gcTime: 0,
    staleTime: Infinity,
  });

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

        {profile.isPending ? (
          <p className="mt-6 text-sm text-slate-600">{t("common.loading")}</p>
        ) : null}

        {profile.error ? (
          <div className="mt-6">
            <p
              role="alert"
              className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700"
            >
              {t(errorKey(profile.error))}
            </p>
            <button
              type="button"
              onClick={() => void profile.refetch()}
              className="mt-4 w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-base font-semibold text-slate-700 hover:bg-slate-50"
            >
              {t("profile.retry")}
            </button>
          </div>
        ) : null}

        {profile.isSuccess ? (
          <ProfileForm initial={toForm(profile.data)} />
        ) : null}
      </section>
    </main>
  );
}
