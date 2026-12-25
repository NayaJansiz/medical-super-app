import { Suspense, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { errorKey } from "../api/errors";
import type { User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import DemoNote from "../components/DemoNote";
import ErrorBoundary from "../components/ErrorBoundary";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { Skeleton } from "../components/states";
import { useToast } from "../components/Toasts";
import { pagesFor } from "./pages";

const itemClass = "flex min-h-11 items-center rounded-lg px-3 py-2";

function Menu({ user, onNavigate }: { user: User; onNavigate: () => void }) {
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
    <>
      <nav aria-label={t("nav.label")}>
        <ul className="flex flex-col gap-1">
          {pagesFor(user.role).map((page) => (
            <li key={page.path}>
              <NavLink
                to={page.path}
                end
                onClick={onNavigate}
                className={({ isActive }) =>
                  `${itemClass} ${
                    isActive
                      ? "bg-white font-medium text-brand-900"
                      : "text-brand-50 hover:bg-brand-700"
                  }`
                }
              >
                {t(page.label)}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="mt-6 border-t border-brand-600 pt-4 lg:mt-auto">
        <p className="px-3 font-medium text-white">
          <bdi>{user.full_name}</bdi>
        </p>
        <p className="px-3 text-sm text-brand-100">{t(`roles.${user.role}`)}</p>
        <div className="mt-3 flex flex-wrap justify-between gap-1">
          <LanguageSwitcher />
          <button
            type="button"
            onClick={() => void handleLogout()}
            disabled={leaving}
            className={`${itemClass} hover:bg-brand-700 disabled:opacity-60`}
          >
            {t("nav.logout")}
          </button>
        </div>
      </div>
    </>
  );
}

export default function AppShell({ user }: { user: User }) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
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
    <div className="min-h-screen lg:flex">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-30 focus:rounded-lg focus:bg-white focus:px-4 focus:py-3"
      >
        {t("nav.skip")}
      </a>
      <header className="on-dark bg-brand-900 px-4 py-3 text-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-72 lg:shrink-0 lg:flex-col lg:overflow-y-auto lg:px-5 lg:py-8">
        <div className="flex items-center justify-between lg:mb-10 lg:px-3">
          <span className="text-lg font-semibold">{t("app.name")}</span>
          <button
            type="button"
            aria-expanded={open}
            aria-controls="menu"
            onClick={() => setOpen(!open)}
            className="min-h-11 rounded-lg border border-brand-200 px-4 lg:hidden"
          >
            {open ? t("common.close") : t("nav.menu")}
          </button>
        </div>
        <div
          id="menu"
          className={`${open ? "block" : "hidden"} pb-2 pt-4 lg:flex lg:flex-1 lg:flex-col lg:p-0`}
        >
          <Menu user={user} onNavigate={() => setOpen(false)} />
        </div>
      </header>
      <div className="min-w-0 flex-1">
        <DemoNote />
        <main
          id="main"
          ref={main}
          tabIndex={-1}
          className="max-w-3xl px-4 py-8 sm:px-8 lg:px-12 lg:py-12"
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
