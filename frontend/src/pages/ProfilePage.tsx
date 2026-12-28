import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Profile, ProfileBody } from "../api/types";
import Button from "../components/Button";
import { controlClass } from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import { ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useFormat } from "../i18n/format";
import { updateCopyFacts } from "../offlineCopy";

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
  const toast = useToast();
  const format = useFormat();
  const [form, setForm] = useState(initial);
  const save = useMutation({
    mutationFn: api.saveMyProfile,
    // On failure the boxes keep what was typed, so nothing is lost.
    onSuccess: (profile) => {
      setForm(toForm(profile));
      updateCopyFacts(profile);
      toast("success", "profile.saved");
    },
  });

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate(toBody(form));
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-6">
      {FIELDS.map((name) => (
        <div key={name} className="flex flex-col gap-1.5">
          <label htmlFor={name} className="font-medium text-ink">
            {t(`profile.fields.${name}`)}
          </label>
          <textarea
            id={name}
            aria-describedby={`${name}-count`}
            rows={4}
            dir="auto"
            maxLength={MAX_LENGTH}
            disabled={save.isPending}
            value={form[name]}
            onChange={(e) => setForm({ ...form, [name]: e.target.value })}
            className={`${controlClass} border-edge`}
          />
          <span id={`${name}-count`} className="text-sm text-ink-muted">
            {t("profile.count", {
              used: format.number(form[name].length),
              max: format.number(MAX_LENGTH),
            })}
          </span>
        </div>
      ))}
      {save.error ? (
        <Notice tone="error">{t(errorKey(save.error))}</Notice>
      ) : null}
      <Button type="submit" disabled={save.isPending} className="self-start">
        {save.isPending ? t("profile.saving") : t("profile.save")}
      </Button>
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
    <>
      <PageHeader title={t("profile.title")} intro={t("profile.intro")} />
      {profile.isPending ? <Skeleton lines={4} /> : null}
      {profile.error ? (
        <ErrorState
          error={profile.error}
          onRetry={() => void profile.refetch()}
        />
      ) : null}
      {profile.isSuccess ? (
        <ProfileForm initial={toForm(profile.data)} />
      ) : null}
    </>
  );
}
