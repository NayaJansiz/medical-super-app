import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Consent, ConsentScope } from "../api/types";
import Button from "../components/Button";
import FormField, { SelectField } from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useFormat } from "../i18n/format";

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

interface ConsentRowProps {
  consent: Consent;
  busy: boolean;
  confirming: boolean;
  onAsk: () => void;
  onCancel: () => void;
  onConfirm: () => void;
}

function ConsentRow({
  consent,
  busy,
  confirming,
  onAsk,
  onCancel,
  onConfirm,
}: ConsentRowProps) {
  const { t } = useTranslation();
  const format = useFormat();
  const active = consent.status === "active";

  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-4">
      <div>
        <p className="font-medium text-slate-950">
          <bdi>{consent.grantee_name ?? t("consents.unknownDoctor")}</bdi>
        </p>
        <p className="text-sm text-slate-700">
          {t(
            consent.scope === "records:write"
              ? "consents.write"
              : "consents.read",
          )}
          {t("common.comma")}
          {t("consents.until", { date: format.date(consent.expires_at) })}
        </p>
        <p
          className={`text-sm font-medium ${active ? "text-brand-700" : "text-slate-600"}`}
        >
          {t(`consents.status.${consent.status}`)}
        </p>
      </div>
      {active && !confirming ? (
        <Button variant="plain" disabled={busy} onClick={onAsk}>
          {t("consents.revoke")}
        </Button>
      ) : null}
      {active && confirming ? (
        <div className="flex flex-wrap gap-2">
          <Button variant="danger" disabled={busy} onClick={onConfirm}>
            {t("consents.confirm")}
          </Button>
          <Button variant="plain" disabled={busy} onClick={onCancel}>
            {t("consents.keep")}
          </Button>
        </div>
      ) : null}
    </li>
  );
}

export default function ConsentsPage() {
  const { t } = useTranslation();
  const toast = useToast();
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
    onSuccess: () => {
      setEmail("");
      toast("success", "consents.granted");
    },
    onSettled: reload,
  });
  const revoke = useMutation({
    mutationFn: api.revokeConsent,
    onSuccess: () => toast("success", "consents.removed"),
    onSettled: async () => {
      await reload();
      setConfirmId("");
    },
  });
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

  return (
    <>
      <PageHeader title={t("consents.title")} intro={t("consents.intro")} />

      <h2 className="mb-4 text-xl font-semibold text-slate-950">
        {t("consents.grantTitle")}
      </h2>
      <form
        onSubmit={handleGrant}
        noValidate
        className="flex max-w-md flex-col gap-5"
      >
        <FormField
          label={t("consents.email")}
          type="email"
          dir="ltr"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <SelectField
          label={t("consents.scope")}
          value={scope}
          onChange={(e) => setScope(e.target.value as ConsentScope)}
        >
          <option value="records:read">{t("consents.read")}</option>
          <option value="records:write">{t("consents.write")}</option>
        </SelectField>
        <FormField
          label={t("consents.expires")}
          type="date"
          min={dateValue(0)}
          max={dateValue(MAX_DAYS)}
          value={expires}
          onChange={(e) => setExpires(e.target.value)}
        />
        {formError ? (
          <Notice tone="error">
            {t(formError)}{" "}
            {formError === ERRORS.PROFILE_REQUIRED ? (
              <Link to="/profile" className="font-semibold underline">
                {t("home.profileLink")}
              </Link>
            ) : null}
          </Notice>
        ) : null}
        <Button type="submit" disabled={busy} className="self-start">
          {t("consents.grant")}
        </Button>
      </form>

      <h2 className="mb-4 mt-12 text-xl font-semibold text-slate-950">
        {t("consents.listTitle")}
      </h2>
      {revoke.error ? (
        <Notice tone="error">{t(errorKey(revoke.error, ERRORS))}</Notice>
      ) : null}
      {list.isPending ? <Skeleton /> : null}
      {list.error ? (
        <ErrorState error={list.error} onRetry={() => void list.refetch()} />
      ) : null}
      {list.data?.length === 0 ? (
        <EmptyState title={t("consents.empty")}>
          {t("consents.emptyHint")}
        </EmptyState>
      ) : null}
      <ul className="divide-y divide-slate-300">
        {list.data?.map((consent) => (
          <ConsentRow
            key={consent.id}
            consent={consent}
            busy={busy}
            confirming={confirmId === consent.id}
            onAsk={() => setConfirmId(consent.id)}
            onCancel={() => setConfirmId("")}
            onConfirm={() => revoke.mutate(consent.id)}
          />
        ))}
      </ul>
    </>
  );
}
