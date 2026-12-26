import { useTranslation } from "react-i18next";

/**
 * Must sit next to any medical content that no named reviewer has approved
 * (SAFETY_RULES.md). The words carry the meaning, not the colour.
 */
export default function UnverifiedBadge() {
  const { t } = useTranslation();
  return (
    <span className="inline-block rounded-md bg-beige px-2.5 py-1 text-sm font-medium text-ink">
      {t("common.unverified")}
    </span>
  );
}
