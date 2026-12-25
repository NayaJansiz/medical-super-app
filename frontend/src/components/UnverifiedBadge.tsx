import { useTranslation } from "react-i18next";

/**
 * Must sit next to any medical content that no named reviewer has approved
 * (SAFETY_RULES.md). The words carry the meaning, not the colour.
 */
export default function UnverifiedBadge() {
  const { t } = useTranslation();
  return (
    <span className="inline-block rounded border border-amber-800 bg-amber-50 px-2 py-0.5 text-sm font-medium text-amber-950">
      {t("common.unverified")}
    </span>
  );
}
