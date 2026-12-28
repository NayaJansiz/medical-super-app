import { Suspense, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { errorKey } from "../api/errors";
import type { User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import Brand from "../components/Brand";
import DemoNote from "../components/DemoNote";
import ErrorBoundary from "../components/ErrorBoundary";
import Icon from "../components/Icon";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { pagesFor } from "./pages";

/** A side menu on a wide screen, tabs along the bottom on a phone. */
function Menu({ user }: { user: User }) {
  const { t } = useTranslation();
  const menu = pagesFor(user.role).filter((page) => !page.hidden);
  return (
    <nav
      aria-label={t("nav.label")}
      className="fixed inset-x-0 bottom-0 z-10 border-t border-line bg-sand px-1 pb-[env(safe-area-inset-bottom)] lg:static lg:border-0 lg:p-0"
    >
      <ul className="flex lg:flex-col lg:gap-1">
        {menu.map((page) => (
          <li key={page.path} className="flex-1">
            <NavLink
              to={page.path}
              end={page.path === "/"}
              className={({ isActive }) =>
                `group flex min-h-14 flex-col items-center justify-center gap-1 rounded-xl px-1 text-center text-sm font-medium leading-tight lg:min-h-11 lg:flex-row lg:justify-start lg:gap-3 lg:px-3 lg:text-start lg:text-base ${
                  isActive
                    ? "text-ink lg:bg-beige"
                    : "text-ink-muted hover:text-ink lg:hover:bg-beige/50"
                }`
              }
            >
              <Icon
                name={page.icon}
                className="group-aria-[current=page]:text-accent"
              />
              <span className="lg:hidden">{t(page.shortLabel)}</span>
              <span className="hidden lg:inline">{t(page.label)}</span>
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function LogoutButton() {
  const { t } = useTranslation();
  const { logout } = useAuth();
  const toast = useToast();
  const [leaving, setLeaving] = useState(false);

  const handleLogout = async () => {
    setLeaving(true);
    try {
      await logout();
    } catch (error) {
      // Still signed in: say so, because someone else may use this device.
      toast("error", errorKey(error));
      setLeaving(false);
    }
  };

  return (
    <button
      type="button"
      onClick={() => void handleLogout()}
      disabled={leaving}
      className="min-h-11 rounded-xl whitespace-nowrap px-2 text-start text-sm font-medium hover:bg-beige lg:px-3 lg:text-base disabled:opacity-60"
    >
      {t("nav.logout")}
    </button>
  );
}

export default function AppShell({ user }: { user: User }) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  const lastPath = useRef(pathname);

  // After a page change, start keyboard and screen reader users at the page.
  useEffect(() => {
    if (lastPath.current === pathname) return;
    lastPath.current = pathname;
    main.current?.focus();
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <div className="min-h-screen pb-20 lg:flex lg:pb-0 print:block print:pb-0">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-30 focus:rounded-xl focus:bg-ink focus:px-4 focus:py-3 focus:text-white"
      >
        {t("nav.skip")}
      </a>
      <header className="print:hidden flex items-center justify-between gap-1 border-line bg-sand px-4 py-2 lg:sticky lg:top-0 lg:h-screen lg:w-72 lg:shrink-0 lg:flex-col lg:items-stretch lg:justify-start lg:overflow-y-auto lg:border-e lg:px-3.5 lg:py-7">
        <div className="lg:mb-8 lg:px-3">
          <Brand />
        </div>
        <Menu user={user} />
        <div className="flex items-center lg:mt-auto lg:flex-col lg:items-stretch lg:border-t lg:border-line lg:pt-4">
          <div className="hidden px-3 pb-2 lg:block">
            <p className="font-medium">
              <bdi>{user.full_name}</bdi>
            </p>
            <p className="text-sm text-ink-muted">{t(`roles.${user.role}`)}</p>
          </div>
          <LanguageSwitcher />
          <LogoutButton />
        </div>
      </header>
      <div className="min-w-0 flex-1">
        <DemoNote />
        <main
          id="main"
          ref={main}
          tabIndex={-1}
          className="mx-auto max-w-5xl px-4 py-8 sm:px-8 lg:px-12 lg:py-10 print:max-w-none print:p-0 print:pt-6"
        >
          <ErrorBoundary key={pathname}>
            <Suspense fallback={<Skeleton />}>
              <Outlet />
            </Suspense>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
