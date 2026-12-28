import { useTranslation } from "react-i18next";

import Brand from "../components/Brand";
import Button from "../components/Button";
import ConfirmButton from "../components/ConfirmButton";
import DemoNote from "../components/DemoNote";
import LanguageSwitcher from "../components/LanguageSwitcher";
import SavedCopy from "../components/SavedCopy";
import { usePageTitle } from "../components/usePageTitle";
import type { OfflineCopy } from "../offlineCopy";

/** Instead of the app, while the server cannot say who is signed in. */
export default function OfflinePage({
  copy,
  onRetry,
  onErase,
}: {
  copy: OfflineCopy;
  onRetry: () => void;
  onErase: () => void;
}) {
  const { t } = useTranslation();
  usePageTitle(t("offline.title"));
  return (
    <div className="min-h-screen">
      <header className="flex items-center justify-between bg-sand px-4 py-2 sm:px-8 print:hidden">
        <Brand />
        <LanguageSwitcher />
      </header>
      <DemoNote />
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-8 print:max-w-none print:p-0 print:pt-6">
        <h1 className="sr-only">{t("offline.title")}</h1>
        <div className="mb-6 print:hidden">
          <Button onClick={onRetry}>{t("common.retry")}</Button>
        </div>
        <SavedCopy copy={copy} />
        <div className="mt-10 border-t border-line pt-6 print:hidden">
          <p className="mb-4 max-w-prose text-sm text-ink-muted">
            {t("offline.eraseHint")}
          </p>
          <ConfirmButton
            label={t("offline.erase")}
            confirmLabel={t("offline.eraseConfirm")}
            keepLabel={t("offline.keep")}
            disabled={false}
            onConfirm={onErase}
          />
        </div>
      </main>
    </div>
  );
}
