import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { buttonClass } from "../components/Button";
import { DrugName, DrugResults, useDrugSearch } from "../components/DrugSearch";
import NightPanel, { bigType } from "../components/NightPanel";
import { usePageTitle } from "../components/usePageTitle";

export default function DrugsPage() {
  const { t } = useTranslation();
  usePageTitle(t("drugs.title"));
  const navigate = useNavigate();
  const saved = useLocation().state as { search?: string } | null;
  const { field, text, searching } = useDrugSearch(
    saved?.search,
    // So that Back returns to these results. Not in the address: which
    // medicine someone looked for is private.
    (search) => navigate(".", { replace: true, state: { search } }),
  );

  return (
    <>
      <NightPanel>
        <h1 className={`relative ${bigType}`}>{t("drugs.heading")}</h1>
        <div className="relative max-w-xl [&_label]:self-start [&_label]:rounded-md [&_label]:bg-night [&_label]:pe-2">
          {field}
        </div>
      </NightPanel>
      <div className="mt-6">
        {searching ? (
          <DrugResults text={text}>
            {(drug) => (
              <Link
                to={`/drugs/${drug.id}`}
                className="block py-5 hover:text-accent"
              >
                <DrugName drug={drug} />
              </Link>
            )}
          </DrugResults>
        ) : null}
      </div>
      <section className={searching ? "border-t border-line pt-8" : "mt-10"}>
        <h2 className="text-lg font-medium">{t("drugs.together")}</h2>
        <p className="mb-5 mt-1 text-ink-muted">{t("drugs.togetherHint")}</p>
        <Link to="/drugs/check" className={buttonClass("plain")}>
          {t("drugs.checkLink")}
        </Link>
      </section>
    </>
  );
}
