import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import DemoNote from "../components/DemoNote";
import LanguageSwitcher from "../components/LanguageSwitcher";

/** The pages before signing in: what the app promises, beside one form. */
export default function WelcomeLayout({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      <header className="on-dark flex flex-col bg-brand-900 px-4 pb-6 pt-3 text-white sm:px-8 lg:w-5/12 lg:px-12 lg:py-10">
        <div className="flex items-center justify-between gap-4">
          <span className="text-lg font-semibold">{t("app.name")}</span>
          <LanguageSwitcher />
        </div>
        <p className="mt-4 max-w-md text-2xl font-semibold leading-snug lg:my-auto lg:text-4xl lg:leading-tight">
          {t("welcome.promise")}
        </p>
      </header>
      <div className="flex flex-1 flex-col">
        <DemoNote />
        <main className="mx-auto w-full max-w-md px-4 py-8 lg:my-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
