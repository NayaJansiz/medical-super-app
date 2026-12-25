import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { errorKey } from "./api/errors";
import { useAuth } from "./auth/AuthContext";
import ConsentsPage from "./pages/ConsentsPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import ProfilePage from "./pages/ProfilePage";
import RegisterPage from "./pages/RegisterPage";

// Waits until we know who is signed in, and says so when we cannot find out.
function SessionGate({ children }: { children: ReactNode }) {
  const { loading, error, retry } = useAuth();
  const { t } = useTranslation();

  if (loading) {
    return <p className="p-6 text-sm text-slate-600">{t("common.loading")}</p>;
  }
  if (error) {
    return (
      <div role="alert" className="p-6 text-sm text-rose-700">
        <p>{t(errorKey(error))}</p>
        <button type="button" onClick={retry} className="mt-2 underline">
          {t("profile.retry")}
        </button>
      </div>
    );
  }
  return <>{children}</>;
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const { pathname } = useLocation();

  // Remember the page, so signing in returns to it.
  return user ? (
    <>{children}</>
  ) : (
    <Navigate to="/login" replace state={{ from: pathname }} />
  );
}

function RedirectIfLoggedIn({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/";

  return user ? <Navigate to={from} replace /> : <>{children}</>;
}

// Convenience only: the server is what really enforces who may see a record.
function PatientOnly({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return user?.role === "patient" ? (
    <>{children}</>
  ) : (
    <Navigate to="/" replace />
  );
}

export default function App() {
  return (
    <SessionGate>
      <Routes>
        <Route
          path="/"
          element={
            <RequireAuth>
              <HomePage />
            </RequireAuth>
          }
        />
        <Route
          path="/profile"
          element={
            <RequireAuth>
              <PatientOnly>
                <ProfilePage />
              </PatientOnly>
            </RequireAuth>
          }
        />
        <Route
          path="/consents"
          element={
            <RequireAuth>
              <PatientOnly>
                <ConsentsPage />
              </PatientOnly>
            </RequireAuth>
          }
        />
        <Route
          path="/login"
          element={
            <RedirectIfLoggedIn>
              <LoginPage />
            </RedirectIfLoggedIn>
          }
        />
        <Route
          path="/register"
          element={
            <RedirectIfLoggedIn>
              <RegisterPage />
            </RedirectIfLoggedIn>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </SessionGate>
  );
}
