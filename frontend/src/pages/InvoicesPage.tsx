import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { buttonClass } from "../components/Button";
import InvoiceRow from "../components/InvoiceRow";
import PageHeader from "../components/PageHeader";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useInvoices } from "../invoices";

/** A patient reads invoices here. The doctor records the cash payment. */
export default function InvoicesPage() {
  const { t } = useTranslation();
  const invoices = useInvoices();
  const unpaid = invoices.data?.filter((item) => item.status === "issued");
  const paid = invoices.data?.filter((item) => item.status === "paid");

  return (
    <>
      <PageHeader title={t("invoices.title")} intro={t("invoices.intro")} />
      <Link to="/visits" className={buttonClass("plain")}>
        {t("invoices.back")}
      </Link>
      <div className="mt-8">
        {invoices.isPending ? <Skeleton /> : null}
        {invoices.error ? (
          <ErrorState
            error={invoices.error}
            onRetry={() => void invoices.refetch()}
          />
        ) : null}
        {invoices.data?.length === 0 ? (
          <EmptyState title={t("invoices.none")} />
        ) : null}
      </div>
      {unpaid?.length ? (
        <section className="mb-10">
          <h2 className="text-xl font-medium">{t("invoices.unpaid")}</h2>
          <ul className="divide-y divide-line">
            {unpaid.map((invoice) => (
              <InvoiceRow key={invoice.id} invoice={invoice} />
            ))}
          </ul>
        </section>
      ) : null}
      {paid?.length ? (
        <section>
          <h2 className="text-xl font-medium">{t("invoices.paid")}</h2>
          <ul className="divide-y divide-line">
            {paid.map((invoice) => (
              <InvoiceRow key={invoice.id} invoice={invoice} />
            ))}
          </ul>
        </section>
      ) : null}
    </>
  );
}
