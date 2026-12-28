import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { CardShareHours, NewCardShare } from "../api/types";
import Button from "../components/Button";
import ConfirmButton from "../components/ConfirmButton";
import { SelectField } from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import QrCode from "../components/QrCode";
import { ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useFormat } from "../i18n/format";
import { sharedCardLink } from "../sharedCard";

const HOURS: CardShareHours[] = [1, 24, 168];

const ERRORS = {
  PROFILE_REQUIRED: "share.errors.profile",
  TOO_MANY_CODES: "share.errors.tooMany",
};

function NewCode({ share }: { share: NewCardShare }) {
  const { t } = useTranslation();
  const format = useFormat();
  const toast = useToast();
  const link = sharedCardLink(share.token);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      toast("success", "share.copied");
    } catch {
      toast("error", "share.copyFailed");
    }
  };

  return (
    // No picture behind the words: this panel is for reading and scanning.
    <section className="on-night rounded-3xl bg-night p-6 text-white sm:p-10">
      <div className="flex flex-col gap-8 sm:flex-row sm:items-center sm:gap-10">
        <div className="w-full max-w-72 shrink-0">
          <QrCode text={link} label={t("share.codeLabel")} />
        </div>
        <div>
          <p className="text-2xl font-medium leading-snug">
            {t("share.ready", { time: format.dateTime(share.expires_at) })}
          </p>
          <p className="mt-3 text-night-muted">{t("share.once")}</p>
          <Button variant="light" className="mt-6" onClick={() => void copy()}>
            {t("share.copy")}
          </Button>
        </div>
      </div>
    </section>
  );
}

export default function ShareCardPage() {
  const { t } = useTranslation();
  const format = useFormat();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [hours, setHours] = useState<CardShareHours>(24);
  // Only in this page's memory: the server cannot show the code again.
  const [made, setMade] = useState<NewCardShare | null>(null);

  const list = useQuery({
    queryKey: queryKeys.cardShares,
    queryFn: api.listCardShares,
  });
  const reload = () =>
    queryClient.invalidateQueries({ queryKey: queryKeys.cardShares });
  const make = useMutation({
    mutationFn: api.shareCard,
    onSuccess: setMade,
    onSettled: reload,
  });
  const cancel = useMutation({
    mutationFn: api.cancelCardShare,
    onSuccess: (_, id) => {
      if (made?.id === id) setMade(null);
      toast("success", "share.cancelled");
    },
    onSettled: reload,
  });
  const busy = make.isPending || cancel.isPending;
  const makeError = make.error ? errorKey(make.error, ERRORS) : "";

  return (
    <>
      <PageHeader title={t("share.title")} intro={t("share.intro")} />

      {made ? <NewCode share={made} /> : null}
      <div className={`flex max-w-md flex-col gap-5 ${made ? "mt-10" : ""}`}>
        <SelectField
          label={t("share.hours")}
          value={hours}
          onChange={(e) => setHours(Number(e.target.value) as CardShareHours)}
        >
          {HOURS.map((option) => (
            <option key={option} value={option}>
              {t(`share.h${option}`)}
            </option>
          ))}
        </SelectField>
        {makeError ? (
          <Notice tone="error">
            {t(makeError)}{" "}
            {makeError === ERRORS.PROFILE_REQUIRED ? (
              <Link to="/profile" className="font-semibold underline">
                {t("home.profileLink")}
              </Link>
            ) : null}
          </Notice>
        ) : null}
        <Button
          variant={made ? "plain" : "primary"}
          disabled={busy}
          className="self-start"
          onClick={() => make.mutate(hours)}
        >
          {t("share.make")}
        </Button>
      </div>

      <h2 className="mb-2 mt-12 text-xl font-semibold">
        {t("share.listTitle")}
      </h2>
      {cancel.error ? (
        <Notice tone="error">{t(errorKey(cancel.error))}</Notice>
      ) : null}
      {list.isPending ? <Skeleton lines={2} /> : null}
      {list.error ? (
        <ErrorState error={list.error} onRetry={() => void list.refetch()} />
      ) : null}
      {list.data?.length === 0 ? (
        <p className="text-ink-muted">{t("share.none")}</p>
      ) : null}
      <ul className="divide-y divide-line">
        {list.data?.map((share) => (
          <li
            key={share.id}
            className="flex flex-wrap items-center justify-between gap-3 py-4"
          >
            <div>
              <p className="font-medium">
                {t("share.until", { time: format.dateTime(share.expires_at) })}
              </p>
              <p className="text-sm text-ink-muted">
                {t("share.made", { time: format.dateTime(share.created_at) })}
              </p>
            </div>
            <ConfirmButton
              label={t("share.cancel")}
              confirmLabel={t("share.confirm")}
              keepLabel={t("share.keep")}
              disabled={busy}
              onConfirm={() => cancel.mutate(share.id)}
            />
          </li>
        ))}
      </ul>
      <Link
        to="/access"
        className="mt-6 inline-flex min-h-11 items-center font-medium text-accent underline"
      >
        {t("share.log")}
      </Link>
    </>
  );
}
