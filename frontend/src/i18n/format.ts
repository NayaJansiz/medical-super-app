import { useTranslation } from "react-i18next";

/** Dates and numbers written the way the current language writes them. */
export function useFormat() {
  const { i18n } = useTranslation();
  const locale = i18n.language === "ar" ? "ar-SY" : "en-GB";
  return {
    date: (iso: string) =>
      new Intl.DateTimeFormat(locale, { dateStyle: "long" }).format(
        new Date(iso),
      ),
    number: (value: number) => new Intl.NumberFormat(locale).format(value),
  };
}
