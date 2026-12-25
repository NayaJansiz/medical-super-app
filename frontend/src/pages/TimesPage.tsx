import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Slot } from "../api/types";
import Button from "../components/Button";
import ConfirmButton from "../components/ConfirmButton";
import FormField, { SelectField } from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useNow } from "../components/useNow";
import { dateInput, useFormat } from "../i18n/format";
import { groupByDay, planSlots } from "../slots";

// The server's limit is 90 days ahead, counted from this minute.
const LAST_DAY = 89;
const LENGTHS = [15, 20, 30, 45, 60];

const REMOVE_ERRORS = {
  SLOT_HAS_APPOINTMENTS: "times.errors.used",
  404: "times.errors.gone",
};

function SpecialtyForm({ initial }: { initial: string }) {
  const { t } = useTranslation();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [specialty, setSpecialty] = useState(initial);
  const save = useMutation({
    mutationFn: api.saveDoctorProfile,
    onSuccess: (profile) => {
      queryClient.setQueryData(queryKeys.doctorProfile, profile);
      setSpecialty(profile.specialty);
      toast("success", "times.specialtySaved");
    },
  });

  return (
    <form
      className="flex max-w-md flex-col items-start gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(specialty.trim());
      }}
    >
      <div className="w-full">
        <FormField
          label={t("times.specialty")}
          required
          minLength={2}
          maxLength={100}
          dir="auto"
          value={specialty}
          onChange={(event) => setSpecialty(event.target.value)}
        />
      </div>
      {save.error ? (
        <Notice tone="error">
          {t(
            errorKey(save.error, {
              VALIDATION_ERROR: "times.errors.specialty",
            }),
          )}
        </Notice>
      ) : null}
      <Button type="submit" disabled={save.isPending}>
        {t("times.saveSpecialty")}
      </Button>
    </form>
  );
}

function AddTimes() {
  const { t } = useTranslation();
  const format = useFormat();
  const now = useNow();
  const queryClient = useQueryClient();
  const [date, setDate] = useState(() => dateInput(1));
  const [from, setFrom] = useState("09:00");
  const [to, setTo] = useState("12:00");
  const [minutes, setMinutes] = useState(30);
  // Times earlier today are over, so they are left out.
  const plan = planSlots(date, from, to, minutes).filter(
    (slot) => new Date(slot.starts_at).getTime() > now,
  );

  const add = useMutation({
    mutationFn: api.addSlots,
    // Some may have been added before a failure, so always reload.
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.mySlots }),
  });
  const edit = (change: () => void) => {
    change();
    add.reset();
  };

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        add.mutate(plan);
      }}
    >
      <div className="grid max-w-3xl gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <FormField
          label={t("times.date")}
          type="date"
          required
          min={dateInput(0)}
          max={dateInput(LAST_DAY)}
          value={date}
          onChange={(event) => edit(() => setDate(event.target.value))}
        />
        <FormField
          label={t("times.from")}
          type="time"
          required
          value={from}
          onChange={(event) => edit(() => setFrom(event.target.value))}
        />
        <FormField
          label={t("times.to")}
          type="time"
          required
          value={to}
          onChange={(event) => edit(() => setTo(event.target.value))}
        />
        <SelectField
          label={t("times.length")}
          value={minutes}
          onChange={(event) =>
            edit(() => setMinutes(Number(event.target.value)))
          }
        >
          {LENGTHS.map((value) => (
            <option key={value} value={value}>
              {t("times.minutes", { shown: format.number(value) })}
            </option>
          ))}
        </SelectField>
      </div>
      <Button
        type="submit"
        className="mt-5"
        disabled={plan.length === 0 || add.isPending}
      >
        {add.isPending
          ? t("times.adding")
          : t("times.add", {
              count: plan.length,
              shown: format.number(plan.length),
            })}
      </Button>
      <div aria-live="polite" className="mt-4 max-w-xl">
        {add.error ? (
          <Notice tone="error">{t(errorKey(add.error))}</Notice>
        ) : null}
        {add.data ? (
          <Notice tone={add.data.overlapping > 0 ? "info" : "success"}>
            {t("times.added", {
              count: add.data.added,
              shown: format.number(add.data.added),
            })}{" "}
            {add.data.overlapping > 0
              ? t("times.overlapping", {
                  count: add.data.overlapping,
                  shown: format.number(add.data.overlapping),
                })
              : null}
          </Notice>
        ) : null}
      </div>
    </form>
  );
}

function SlotList({ slots }: { slots: Slot[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const now = useNow();
  const toast = useToast();
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: api.deleteSlot,
    onSuccess: () => toast("success", "times.removed"),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.mySlots }),
  });

  if (slots.length === 0) {
    return (
      <EmptyState title={t("times.none")}>{t("times.noneHint")}</EmptyState>
    );
  }
  return (
    <>
      {remove.error ? (
        <Notice tone="error">{t(errorKey(remove.error, REMOVE_ERRORS))}</Notice>
      ) : null}
      {groupByDay(slots).map((day) => (
        <section key={day[0].id} className="mt-6">
          <h3 className="font-medium">{format.day(day[0].starts_at, now)}</h3>
          <ul className="divide-y divide-line">
            {day.map((slot) => (
              <li
                key={slot.id}
                className="flex min-h-16 flex-wrap items-center justify-between gap-2 py-2"
              >
                <p>
                  {t("times.range", {
                    from: format.time(slot.starts_at),
                    to: format.time(slot.ends_at),
                  })}
                </p>
                {slot.is_booked ? (
                  <p className="text-sm text-accent">{t("times.booked")}</p>
                ) : (
                  <ConfirmButton
                    label={t("times.remove")}
                    confirmLabel={t("times.removeConfirm")}
                    keepLabel={t("times.keep")}
                    disabled={remove.isPending}
                    onConfirm={() => remove.mutate(slot.id)}
                  />
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}

export default function TimesPage() {
  const { t } = useTranslation();
  const profile = useQuery({
    queryKey: queryKeys.doctorProfile,
    queryFn: api.getDoctorProfile,
  });
  const slots = useQuery({
    queryKey: queryKeys.mySlots,
    queryFn: api.listMySlots,
    enabled: Boolean(profile.data),
  });

  return (
    <>
      <PageHeader title={t("times.title")} intro={t("times.intro")} />
      {profile.isPending ? <Skeleton /> : null}
      {profile.error ? (
        <ErrorState
          error={profile.error}
          onRetry={() => void profile.refetch()}
        />
      ) : null}
      {profile.data === null ? (
        <>
          <p className="mb-5 max-w-prose">{t("times.specialtyFirst")}</p>
          <SpecialtyForm initial="" />
        </>
      ) : null}
      {profile.data ? (
        <>
          <h2 className="mb-4 text-xl font-medium">{t("times.addTitle")}</h2>
          <AddTimes />
          <h2 className="mb-4 mt-12 text-xl font-medium">
            {t("times.upcoming")}
          </h2>
          {slots.isPending ? <Skeleton /> : null}
          {slots.error ? (
            <ErrorState
              error={slots.error}
              onRetry={() => void slots.refetch()}
            />
          ) : null}
          {slots.data ? <SlotList slots={slots.data} /> : null}
          <h2 className="mb-4 mt-12 text-xl font-medium">
            {t("times.aboutYou")}
          </h2>
          <SpecialtyForm initial={profile.data.specialty} />
        </>
      ) : null}
    </>
  );
}
