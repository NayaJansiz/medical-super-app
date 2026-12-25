import { useEffect } from "react";
import { useTranslation } from "react-i18next";

/** The page's only h1. Also names the browser tab. */
export default function PageHeader({
  title,
  intro,
}: {
  title: string;
  intro?: string;
}) {
  const { t } = useTranslation();
  const appName = t("app.name");

  useEffect(() => {
    document.title = `${title} | ${appName}`;
  }, [title, appName]);

  return (
    <header className="mb-8">
      <h1 className="text-3xl font-medium leading-tight tracking-tight rtl:tracking-normal text-ink">
        {title}
      </h1>
      {intro ? (
        <p className="mt-2 max-w-prose text-ink-muted">{intro}</p>
      ) : null}
    </header>
  );
}
