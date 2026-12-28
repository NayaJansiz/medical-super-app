import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Reading, ReadingKind } from "../api/types";
import Button from "../components/Button";
import ConfirmButton from "../components/ConfirmButton";
import FormField, { SelectField } from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import ReadingRow from "../components/ReadingRow";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useNow } from "../components/useNow";
import { timeInput } from "../i18n/format";

const KINDS: ReadingKind[] = ["blood_pressure", "blood_sugar", "weight"];
const ADVICE_HOURS = 24;

const ERRORS = {
  PROFILE_REQUIRED: "readings.errors.profile",
  VALIDATION_ERROR: "readings.errors.invalid",
};

function ReadingForm() {
  const { t } = useTranslation();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [kind, setKind] = useState<ReadingKind>("blood_pressure");
  const [value, setValue] = useState("");
  const [lower, setLower] = useState("");
  const [when, setWhen] = useState(timeInput);
  const pressure = kind === "blood_pressure";

  const add = useMutation({
    mutationFn: api.addReading,
    onSuccess: () => {
      setValue("");
      setLower("");
      setWhen(timeInput());
      toast("success", "readings.saved");
      return queryClient.invalidateQueries({ queryKey: queryKeys.readings });
    },
  });

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    add.mutate({
      kind,
      value: Number(value),
      diastolic: pressure ? Number(lower) : null,
      measured_at: new Date(when).toISOString(),
    });
  };

  const number = {
    type: "number",
    inputMode: "decimal",
    step: "0.1",
    min: "1",
    required: true,
  } as const;

  return (
    <form onSubmit={handleSubmit} className="flex max-w-md flex-col gap-5">
      <h2 className="text-xl font-medium">{t("readings.add")}</h2>
      <SelectField
        label={t("readings.kind")}
        value={kind}
        onChange={(e) => {
          setKind(e.target.value as ReadingKind);
          setValue("");
          setLower("");
        }}
      >
        {KINDS.map((option) => (
          <option key={option} value={option}>
            {t(`readings.kinds.${option}`)}
          </option>
        ))}
      </SelectField>
      <FormField
        label={
          pressure
            ? t("readings.upper")
            : t("readings.value", {
                kind: t(`readings.kinds.${kind}`),
                unit: t(`readings.units.${kind}`),
              })
        }
        {...number}
        value={value}
        onChange={(e) => setValue(e.target.value)}
      />
      {pressure ? (
        <FormField
          label={t("readings.lower")}
          {...number}
          value={lower}
          onChange={(e) => setLower(e.target.value)}
        />
      ) : null}
      <FormField
        label={t("readings.when")}
        type="datetime-local"
        required
        value={when}
        onChange={(e) => setWhen(e.target.value)}
      />
      {add.error ? (
        <Notice tone="error">{t(errorKey(add.error, ERRORS))}</Notice>
      ) : null}
      <Button type="submit" disabled={add.isPending} className="self-start">
        {t("readings.save")}
      </Button>
    </form>
  );
}

/**
 * What to do now, while the latest reading of its kind is flagged and recent.
 * A better reading takes the advice away.
 */
function Advice({ readings }: { readings: Reading[] }) {
  const { t } = useTranslation();
  const now = useNow();
  const urgent = KINDS.map((kind) =>
    // Newest first.
    readings.find((reading) => reading.kind === kind),
  ).filter(
    (reading) =>
      reading?.flag &&
      now - new Date(reading.measured_at).getTime() < ADVICE_HOURS * 3_600_000,
  ) as Reading[];
  if (urgent.length === 0) return null;
  return (
    <div className="mb-8">
      <Notice tone="error">
        {urgent.map(({ id, flag }) => (
          <div key={id} className="mb-3 text-base">
            <p className="font-medium">{t(`readings.flags.${flag}`)}</p>
            <p>{t(`readings.advice.${flag}`)}</p>
          </div>
        ))}
        <p>{t("readings.notWatched")}</p>
      </Notice>
    </div>
  );
}

export default function ReadingsPage() {
  const { t } = useTranslation();
  const toast = useToast();
  const queryClient = useQueryClient();
  const readings = useQuery({
    queryKey: queryKeys.readings,
    queryFn: api.listReadings,
  });
  const remove = useMutation({
    mutationFn: api.removeReading,
    onSuccess: () => toast("success", "readings.removed"),
    onError: (error) => toast("error", errorKey(error)),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.readings }),
  });

  return (
    <>
      <PageHeader title={t("readings.title")} intro={t("readings.intro")} />
      <Advice readings={readings.data ?? []} />
      <ReadingForm />
      <h2 className="mt-12 text-xl font-medium">{t("readings.list")}</h2>
      <p className="mb-4 mt-1 max-w-prose text-sm text-ink-muted">
        {t("readings.note")}
      </p>
      {readings.isPending ? <Skeleton /> : null}
      {readings.error ? (
        <ErrorState
          error={readings.error}
          onRetry={() => void readings.refetch()}
        />
      ) : null}
      {readings.data?.length === 0 ? (
        <EmptyState title={t("readings.empty")} />
      ) : null}
      <ul className="divide-y divide-line">
        {readings.data?.map((reading) => (
          <ReadingRow key={reading.id} reading={reading}>
            <ConfirmButton
              label={t("readings.remove")}
              confirmLabel={t("readings.removeConfirm")}
              keepLabel={t("readings.keep")}
              disabled={remove.isPending}
              onConfirm={() => remove.mutate(reading.id)}
            />
          </ReadingRow>
        ))}
      </ul>
    </>
  );
}
