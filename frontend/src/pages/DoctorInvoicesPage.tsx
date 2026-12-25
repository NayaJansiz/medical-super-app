import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import type { Appointment, Invoice } from "../api/types";
import Button from "../components/Button";
import ConfirmButton from "../components/ConfirmButton";
import FormField, { SelectField } from "../components/FormField";
import InvoiceRow from "../components/InvoiceRow";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { useFormat } from "../i18n/format";
import { readAmount, useInvoices } from "../invoices";
import { useVisits } from "../visits";

const CURRENCIES = ["SYP", "USD"];

const ERRORS = {
  INVOICE_EXISTS: "invoices.errors.exists",
  APPOINTMENT_NOT_COMPLETED: "invoices.errors.notCompleted",
  ALREADY_PAID: "invoices.errors.paid",
};

function InvoiceForm({
  visit,
  onClose,
}: {
  visit: Appointment;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [typed, setTyped] = useState("");
  const [currency, setCurrency] = useState(CURRENCIES[0]);
  const [description, setDescription] = useState("");
  const [checked, setChecked] = useState(false);
  const amount = readAmount(typed);

  const send = useMutation({
    mutationFn: api.createInvoice,
    onSuccess: () => {
      toast("success", "invoices.sent");
      onClose();
    },
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.invoices }),
  });

  return (
    <form
      noValidate
      className="mt-2 flex w-full max-w-xl flex-col items-start gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        setChecked(true);
        if (amount === null) return;
        send.mutate({
          appointment_id: visit.id,
          amount,
          currency,
          description: description.trim() || null,
        });
      }}
    >
      <div className="grid w-full gap-4 sm:grid-cols-2">
        <FormField
          label={t("invoices.amount")}
          inputMode="numeric"
          autoComplete="off"
          required
          value={typed}
          error={
            checked && amount === null ? t("invoices.errors.amount") : undefined
          }
          onChange={(event) => setTyped(event.target.value)}
        />
        <SelectField
          label={t("invoices.currency")}
          value={currency}
          onChange={(event) => setCurrency(event.target.value)}
        >
          {CURRENCIES.map((code) => (
            <option key={code} value={code}>
              {t(`invoices.currencies.${code}`)}
            </option>
          ))}
        </SelectField>
      </div>
      <div className="w-full">
        <FormField
          label={t("invoices.description")}
          maxLength={200}
          dir="auto"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
      </div>
      {send.error ? (
        <Notice tone="error">{t(errorKey(send.error, ERRORS))}</Notice>
      ) : null}
      <p className="text-sm text-ink-muted">{t("invoices.final")}</p>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={send.isPending}>
          {amount === null
            ? t("invoices.send")
            : t("invoices.sendAmount", {
                amount: format.money(amount, currency),
              })}
        </Button>
        <Button variant="plain" onClick={onClose}>
          {t("invoices.close")}
        </Button>
      </div>
    </form>
  );
}

/** The record of money received. The server only ever adds to it. */
function Payments({ invoices }: { invoices: Invoice[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const payments = useQuery({
    queryKey: queryKeys.payments,
    queryFn: api.listPayments,
  });
  const patients = new Map(invoices.map((i) => [i.id, i.patient_name]));

  if (payments.isPending) return <Skeleton />;
  if (payments.error) {
    return (
      <ErrorState
        error={payments.error}
        onRetry={() => void payments.refetch()}
      />
    );
  }
  if (payments.data.length === 0) {
    return <p className="text-ink-muted">{t("invoices.noPayments")}</p>;
  }
  return (
    <ul className="divide-y divide-line">
      {payments.data.map((payment) => (
        <li
          key={payment.id}
          className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-4"
        >
          <p>
            <bdi>
              {patients.get(payment.invoice_id) ?? t("visits.unknownPatient")}
            </bdi>
          </p>
          <p className="font-medium">
            {format.money(payment.amount, payment.currency)}
          </p>
          <p className="w-full text-sm text-ink-muted">
            {t("invoices.cashOn", {
              date: format.dateTime(payment.created_at),
            })}
          </p>
        </li>
      ))}
    </ul>
  );
}

export default function DoctorInvoicesPage() {
  const { t } = useTranslation();
  const format = useFormat();
  const toast = useToast();
  const queryClient = useQueryClient();
  const visits = useVisits();
  const invoices = useInvoices();
  const [openId, setOpenId] = useState("");
  const pay = useMutation({
    mutationFn: api.payInvoice,
    onSuccess: () => toast("success", "invoices.recorded"),
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.invoices }),
        queryClient.invalidateQueries({ queryKey: queryKeys.payments }),
      ]),
  });

  const error = visits.error ?? invoices.error;
  if (error) {
    return (
      <>
        <PageHeader title={t("invoices.title")} />
        <ErrorState
          error={error}
          onRetry={() => {
            void visits.refetch();
            void invoices.refetch();
          }}
        />
      </>
    );
  }
  if (!visits.data || !invoices.data) {
    return (
      <>
        <PageHeader title={t("invoices.title")} />
        <Skeleton />
      </>
    );
  }

  const invoiced = new Set(invoices.data.map((item) => item.appointment_id));
  const toInvoice = visits.data
    .filter((visit) => visit.status === "completed" && !invoiced.has(visit.id))
    .reverse();
  const unpaid = invoices.data.filter((item) => item.status === "issued");

  return (
    <>
      <PageHeader
        title={t("invoices.title")}
        intro={t("invoices.introDoctor")}
      />
      <section className="mb-10">
        <h2 className="mb-3 text-xl font-medium">{t("invoices.toInvoice")}</h2>
        {toInvoice.length === 0 ? (
          <EmptyState title={t("invoices.nothingToInvoice")}>
            {t("invoices.nothingToInvoiceHint")}
          </EmptyState>
        ) : null}
        <ul className="divide-y divide-line">
          {toInvoice.map((visit) => (
            <li
              key={visit.id}
              className="flex flex-wrap items-center justify-between gap-3 py-4"
            >
              <div>
                <p className="font-medium">
                  <bdi>{visit.patient_name ?? t("visits.unknownPatient")}</bdi>
                </p>
                <p className="text-sm text-ink-muted">
                  {format.dateTime(visit.starts_at)}
                </p>
              </div>
              {openId === visit.id ? (
                <div className="w-full">
                  <InvoiceForm visit={visit} onClose={() => setOpenId("")} />
                </div>
              ) : (
                <Button variant="plain" onClick={() => setOpenId(visit.id)}>
                  {t("invoices.write")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      </section>

      {pay.error ? (
        <div className="mb-4">
          <Notice tone="error">{t(errorKey(pay.error, ERRORS))}</Notice>
        </div>
      ) : null}
      {unpaid.length > 0 ? (
        <section className="mb-10">
          <h2 className="text-xl font-medium">{t("invoices.unpaid")}</h2>
          <ul className="divide-y divide-line">
            {unpaid.map((invoice) => (
              <InvoiceRow key={invoice.id} invoice={invoice}>
                <ConfirmButton
                  label={t("invoices.pay")}
                  confirmLabel={t("invoices.payConfirm")}
                  keepLabel={t("visits.notYet")}
                  disabled={pay.isPending}
                  onConfirm={() => pay.mutate(invoice.id)}
                />
              </InvoiceRow>
            ))}
          </ul>
        </section>
      ) : null}

      <section>
        <h2 className="mb-2 text-xl font-medium">{t("invoices.payments")}</h2>
        <Payments invoices={invoices.data} />
      </section>
    </>
  );
}
