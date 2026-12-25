import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Doctor, Slot } from "../api/types";
import Button from "../components/Button";
import FormField from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useNow } from "../components/useNow";
import { dayKey, useFormat } from "../i18n/format";

const ERRORS = {
  SLOT_UNAVAILABLE: "book.errors.taken",
  PROFILE_REQUIRED: "book.errors.profile",
  404: "book.errors.taken",
};

function DoctorPicker({
  doctors,
  onPick,
}: {
  doctors: Doctor[];
  onPick: (id: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [search, setSearch] = useState("");
  const wanted = search.trim().toLocaleLowerCase(i18n.language);
  const found = doctors.filter((doctor) =>
    `${doctor.full_name ?? ""} ${doctor.specialty}`
      .toLocaleLowerCase(i18n.language)
      .includes(wanted),
  );

  if (doctors.length === 0) {
    return <EmptyState title={t("book.noDoctors")} />;
  }
  return (
    <>
      <div className="max-w-md">
        <FormField
          label={t("book.search")}
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      {found.length === 0 ? (
        <p role="status" className="mt-6 text-ink-muted">
          {t("book.noMatch")}
        </p>
      ) : null}
      <ul className="mt-4 divide-y divide-line">
        {found.map((doctor) => (
          <li
            key={doctor.id}
            className="flex flex-wrap items-center justify-between gap-3 py-4"
          >
            <div>
              <p className="text-lg font-medium">
                <bdi>{doctor.full_name ?? t("consents.unknownDoctor")}</bdi>
              </p>
              <p className="text-ink-muted">
                <bdi>{doctor.specialty}</bdi>
              </p>
            </div>
            <Button
              variant="plain"
              onClick={() => onPick(doctor.id)}
              aria-label={t("book.seeTimesOf", { name: doctor.full_name })}
            >
              {t("book.seeTimes")}
            </Button>
          </li>
        ))}
      </ul>
    </>
  );
}

function groupByDay(slots: Slot[]): Slot[][] {
  const days = new Map<string, Slot[]>();
  for (const slot of slots) {
    const key = dayKey(slot.starts_at);
    days.set(key, [...(days.get(key) ?? []), slot]);
  }
  return [...days.values()];
}

function TimePicker({
  doctor,
  onBack,
}: {
  doctor: Doctor;
  onBack: () => void;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const now = useNow();
  const toast = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [slotId, setSlotId] = useState("");

  const slots = useQuery({
    queryKey: queryKeys.slots(doctor.id),
    queryFn: () => api.listSlots(doctor.id),
    // Someone else may take a time at any moment.
    staleTime: 0,
  });
  const book = useMutation({
    mutationFn: api.requestAppointment,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.appointments });
      toast("success", "book.sent");
      navigate("/visits");
    },
    onError: () => {
      setSlotId("");
      void slots.refetch();
    },
  });

  const open = (slots.data ?? []).filter(
    (slot) => !slot.is_booked && new Date(slot.starts_at).getTime() > now,
  );
  // The chosen time can disappear when the list is refreshed.
  const chosen = open.find((slot) => slot.id === slotId);
  const problem = book.error ? errorKey(book.error, ERRORS) : "";

  return (
    <>
      <div className="mb-8 flex flex-wrap items-center justify-between gap-3 border-b border-line pb-6">
        <div>
          <h2 className="text-xl font-medium">
            <bdi>{doctor.full_name ?? t("consents.unknownDoctor")}</bdi>
          </h2>
          <p className="text-ink-muted">
            <bdi>{doctor.specialty}</bdi>
          </p>
        </div>
        <Button variant="plain" onClick={onBack}>
          {t("book.otherDoctor")}
        </Button>
      </div>

      {problem ? (
        <div className="mb-6">
          <Notice tone="error">
            {t(problem)}{" "}
            {problem === ERRORS.PROFILE_REQUIRED ? (
              <Link to="/profile" className="font-semibold underline">
                {t("home.profileLink")}
              </Link>
            ) : null}
          </Notice>
        </div>
      ) : null}
      {slots.isPending ? <Skeleton /> : null}
      {slots.error ? (
        <ErrorState error={slots.error} onRetry={() => void slots.refetch()} />
      ) : null}
      {slots.data && open.length === 0 ? (
        <EmptyState title={t("book.noTimes")}>
          {t("book.noTimesHint")}
        </EmptyState>
      ) : null}

      {open.length > 0 ? (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (chosen) book.mutate(chosen.id);
          }}
        >
          <p className="mb-6 text-ink-muted">{t("book.localTime")}</p>
          {groupByDay(open).map((day) => (
            <fieldset key={day[0].id} className="mb-7">
              <legend className="mb-3 font-medium">
                {format.day(day[0].starts_at, now)}
              </legend>
              <div className="flex flex-wrap gap-2.5">
                {day.map((slot) => (
                  <label key={slot.id} className="relative cursor-pointer">
                    <input
                      type="radio"
                      name="slot"
                      value={slot.id}
                      checked={slot.id === chosen?.id}
                      onChange={() => setSlotId(slot.id)}
                      className="peer absolute inset-0 h-full w-full cursor-pointer opacity-0"
                    />
                    <span className="flex min-h-12 min-w-24 items-center justify-center rounded-xl border border-edge bg-paper px-4 font-medium peer-checked:border-accent peer-checked:bg-accent peer-checked:text-white peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent">
                      {format.time(slot.starts_at)}
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
          <Button type="submit" disabled={!chosen || book.isPending}>
            {chosen
              ? t("book.askFor", {
                  day: format.day(chosen.starts_at, now),
                  time: format.time(chosen.starts_at),
                })
              : t("book.pickFirst")}
          </Button>
          <p className="mt-3 text-sm text-ink-muted">{t("book.confirmNote")}</p>
        </form>
      ) : null}
    </>
  );
}

export default function BookVisitPage() {
  const { t } = useTranslation();
  // The doctor is in the address, so the back button returns to the list.
  const [params, setParams] = useSearchParams();
  const doctors = useQuery({
    queryKey: queryKeys.doctors,
    queryFn: api.listDoctors,
  });
  const doctor = doctors.data?.find((item) => item.id === params.get("doctor"));

  return (
    <>
      <PageHeader title={t("visits.book")} intro={t("book.intro")} />
      {doctors.isPending ? <Skeleton /> : null}
      {doctors.error ? (
        <ErrorState
          error={doctors.error}
          onRetry={() => void doctors.refetch()}
        />
      ) : null}
      {doctors.data && !doctor ? (
        <DoctorPicker
          doctors={doctors.data}
          onPick={(id) => setParams({ doctor: id })}
        />
      ) : null}
      {doctor ? (
        <TimePicker
          key={doctor.id}
          doctor={doctor}
          onBack={() => setParams({})}
        />
      ) : null}
    </>
  );
}
