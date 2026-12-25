import { useTranslation } from "react-i18next";

/** Shown on every page until real patient data is allowed (Gate G3). */
export default function DemoNote() {
  const { t } = useTranslation();
  return (
    <p className="bg-amber-100 px-4 py-2 text-center text-sm text-amber-950">
      {t("common.demo")}
    </p>
  );
}
