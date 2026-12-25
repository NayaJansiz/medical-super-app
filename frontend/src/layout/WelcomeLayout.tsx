import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import Brand from "../components/Brand";
import DemoNote from "../components/DemoNote";
import Heartbeats from "../components/Heartbeats";
import LanguageSwitcher from "../components/LanguageSwitcher";

/** The pages before signing in: what the app promises, beside one form. */
export default function WelcomeLayout({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      <div className="on-night relative flex flex-col overflow-hidden bg-night text-white lg:flex-1">
        <Heartbeats horizon={0.5} />
        <header className="relative flex items-center justify-between gap-4 px-4 py-4 sm:px-8 lg:px-14 lg:py-8">
          <Brand />
          <LanguageSwitcher />
        </header>
        <div className="relative px-4 pb-40 pt-6 sm:px-8 lg:px-14 lg:pt-16">
          <p className="max-w-3xl text-4xl [text-wrap:balance] font-medium leading-tight tracking-tight sm:text-5xl lg:text-7xl lg:leading-[1.08] rtl:leading-snug rtl:tracking-normal rtl:lg:text-6xl rtl:lg:leading-snug">
            {t("welcome.promise")}
          </p>
          <p className="mt-5 max-w-md text-lg text-night-muted">
            {t("welcome.detail")}
          </p>
        </div>
      </div>
      <div className="flex flex-col lg:w-[30rem] lg:shrink-0">
        <DemoNote />
        <main className="mx-auto w-full max-w-md px-4 py-8 sm:px-8 lg:my-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
