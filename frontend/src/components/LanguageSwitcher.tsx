import { useTranslation } from "react-i18next";

import { setLanguage } from "../i18n";

/** Offers the other language, written in that language. */
export default function LanguageSwitcher() {
  const { i18n, t } = useTranslation();
  const other = i18n.language === "ar" ? "en" : "ar";

  return (
    <button
      type="button"
      lang={other}
      onClick={() => setLanguage(other)}
      className="min-h-11 rounded-xl px-2 text-start text-sm lg:px-3 lg:text-base font-medium underline decoration-1 underline-offset-4 hover:decoration-2"
    >
      {other === "en" ? t("common.english") : t("common.arabic")}
    </button>
  );
}
