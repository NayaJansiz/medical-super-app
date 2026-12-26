import { useEffect } from "react";
import { useTranslation } from "react-i18next";

/** Names the browser tab. */
export function usePageTitle(title: string) {
  const { t } = useTranslation();
  const appName = t("app.name");
  useEffect(() => {
    document.title = `${title} | ${appName}`;
  }, [title, appName]);
}
