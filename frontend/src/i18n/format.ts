import { useTranslation } from "react-i18next";

/** The person's own calendar day, for grouping and comparing. */
export function dayKey(time: number | string): string {
  const date = new Date(time);
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
}

/** YYYY-MM-DD in the person's own time zone, for <input type="date">. */
export function dateInput(daysFromToday: number): string {
  const d = new Date();
  d.setDate(d.getDate() + daysFromToday);
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${month}-${day}`;
}

/** Now, for <input type="datetime-local">, in the person's own time zone. */
export function timeInput(): string {
  const now = new Date();
  const pad = (part: number) => String(part).padStart(2, "0");
  return `${dateInput(0)}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

function nextDay(time: number): Date {
  const date = new Date(time);
  date.setDate(date.getDate() + 1);
  return date;
}

const localeOf = (language: string) => (language === "ar" ? "ar-SY" : "en-GB");

/** A long date in a given language, whichever one the app is set to. */
export function dateIn(language: string, iso: string): string {
  return new Intl.DateTimeFormat(localeOf(language), {
    dateStyle: "long",
  }).format(new Date(iso));
}

/** Dates and numbers written the way the current language writes them. */
export function useFormat() {
  const { t, i18n } = useTranslation();
  const locale = localeOf(i18n.language);
  const format = (iso: string, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(locale, options).format(new Date(iso));

  return {
    date: (iso: string) => dateIn(i18n.language, iso),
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
    /** Whole amounts only, as the server stores them. */
    money: (amount: number, currency: string) =>
      new Intl.NumberFormat(locale, {
        style: "currency",
        currency,
        maximumFractionDigits: 0,
      }).format(amount),
    number: (value: number) => new Intl.NumberFormat(locale).format(value),
  };
}
