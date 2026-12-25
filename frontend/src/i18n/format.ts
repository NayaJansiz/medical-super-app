import { useTranslation } from "react-i18next";

/** The person's own calendar day, for grouping and comparing. */
export function dayKey(time: number | string): string {
  const date = new Date(time);
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
}

function nextDay(time: number): Date {
  const date = new Date(time);
  date.setDate(date.getDate() + 1);
  return date;
}

/** Dates and numbers written the way the current language writes them. */
export function useFormat() {
  const { t, i18n } = useTranslation();
  const locale = i18n.language === "ar" ? "ar-SY" : "en-GB";
  const format = (iso: string, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(locale, options).format(new Date(iso));

  return {
    date: (iso: string) => format(iso, { dateStyle: "long" }),
    time: (iso: string) => format(iso, { timeStyle: "short" }),
    dateTime: (iso: string) =>
      format(iso, { dateStyle: "long", timeStyle: "short" }),
    /** "Today", "Tomorrow", or the weekday and date. */
    day: (iso: string, now: number) => {
      if (dayKey(iso) === dayKey(now)) return t("common.today");
      if (dayKey(iso) === dayKey(nextDay(now).getTime())) {
        return t("common.tomorrow");
      }
      return format(iso, { weekday: "long", day: "numeric", month: "long" });
    },
    number: (value: number) => new Intl.NumberFormat(locale).format(value),
  };
}
