import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { buttonClass } from "../components/Button";
import DrugSearch, { DrugDetails } from "../components/DrugSearch";
import PageHeader from "../components/PageHeader";

export default function DrugsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const saved = useLocation().state as { search?: string } | null;

  return (
    <>
      <PageHeader title={t("drugs.title")} intro={t("drugs.intro")} />
      <p className="mb-8">
        <Link to="/drugs/check" className={buttonClass("plain")}>
          {t("drugs.checkLink")}
        </Link>
      </p>
      <DrugSearch
        initial={saved?.search}
        // So that Back returns to these results. Not in the address: which
        // medicine someone looked for is private.
        onSearch={(search) =>
          navigate(".", { replace: true, state: { search } })
        }
      >
        {(drug) => (
          <Link
            to={`/drugs/${drug.id}`}
            className="-mx-3 block rounded-xl px-3 py-4 hover:bg-sand"
          >
            <span className="block font-medium underline underline-offset-4">
              <bdi>{drug.brand}</bdi>
            </span>
            <span className="text-sm text-ink-muted">
              <DrugDetails
                parts={[drug.active_ingredient, drug.strength, drug.form]}
              />
            </span>
          </Link>
        )}
      </DrugSearch>
    </>
  );
}
