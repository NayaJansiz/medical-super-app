import { useTranslation } from "react-i18next";

import Icon from "./Icon";

export default function Brand() {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-2 whitespace-nowrap text-base sm:text-lg font-semibold">
      <Icon name="pulse" />
      {t("app.name")}
    </span>
  );
}
