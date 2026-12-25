import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { Invoice } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { useFormat } from "../i18n/format";

/** One invoice, with the other person's name and what can be done. */
export default function InvoiceRow({
  invoice,
  children,
}: {
  invoice: Invoice;
  children?: ReactNode;
}) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const format = useFormat();
  const other =
    user?.role === "doctor"
      ? (invoice.patient_name ?? t("visits.unknownPatient"))
      : (invoice.doctor_name ?? t("consents.unknownDoctor"));

  return (
    <li className="flex flex-wrap items-end justify-between gap-4 py-5">
      <div>
        <p className="text-2xl font-medium tracking-tight rtl:tracking-normal">
          {format.money(invoice.amount, invoice.currency)}
        </p>
        <p className="mt-1">
          <bdi>{other}</bdi>
        </p>
        {invoice.description ? (
          <p className="break-words">
            <bdi>{invoice.description}</bdi>
          </p>
        ) : null}
        <p className="text-sm text-ink-muted">
          {invoice.paid_at
            ? t("invoices.paidOn", { date: format.date(invoice.paid_at) })
            : t("invoices.sentOn", { date: format.date(invoice.issued_at) })}
        </p>
      </div>
      {children}
    </li>
  );
}
