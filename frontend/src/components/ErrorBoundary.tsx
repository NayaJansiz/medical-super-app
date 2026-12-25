import { Component, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import Button from "./Button";
import Notice from "./Notice";

function Crashed() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col items-start gap-4 p-4">
      <Notice tone="error">{t("errors.CRASHED")}</Notice>
      <Button onClick={() => window.location.reload()}>
        {t("common.reload")}
      </Button>
    </div>
  );
}

/**
 * Keeps one broken page from blanking the whole app. It also catches a page
 * file that is gone because a new version was deployed: reloading fixes it.
 */
export default class ErrorBoundary extends Component<
  { children: ReactNode },
  { crashed: boolean }
> {
  state = { crashed: false };

  static getDerivedStateFromError() {
    return { crashed: true };
  }

  render() {
    return this.state.crashed ? <Crashed /> : this.props.children;
  }
}
