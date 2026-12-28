import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import { ErrorState, Skeleton } from "./components/states";
import AppShell from "./layout/AppShell";
import { pagesFor } from "./layout/pages";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import { SHARED_CARD_PATH } from "./sharedCard";

const SharedCardPage = lazy(() => import("./pages/SharedCardPage"));

function SignedInOnly() {
  const { user } = useAuth();
  const { pathname } = useLocation();

  // Remember the page, so signing in returns to it.
  return user ? (
    <AppShell user={user} />
  ) : (
    <Navigate to="/login" replace state={{ from: pathname }} />
  );
}

function SignedOutOnly({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/";

  return user ? <Navigate to={from} replace /> : <>{children}</>;
}

export default function App() {
  const { user, loading, error, retry } = useAuth();
  const { pathname } = useLocation();

  // For people without an account, so it does not wait to know who is here.
  if (pathname === SHARED_CARD_PATH) {
    return (
      <Suspense fallback={<Skeleton />}>
        <SharedCardPage />
      </Suspense>
    );
  }

  // Until we know who is signed in, show neither the app nor the login page.
  if (loading || error) {
    return (
      <main className="mx-auto max-w-md px-4 py-16">
        {error ? <ErrorState error={error} onRetry={retry} /> : <Skeleton />}
      </main>
    );
  }

  return (
    <Routes>
      <Route
        path="/login"
        element={
          <SignedOutOnly>
            <LoginPage />
          </SignedOutOnly>
        }
      />
      <Route
        path="/register"
        element={
          <SignedOutOnly>
            <RegisterPage />
          </SignedOutOnly>
        }
      />
      <Route element={<SignedInOnly />}>
        {user
          ? pagesFor(user.role).map(({ path, component: Page }) => (
              <Route key={path} path={path} element={<Page />} />
            ))
          : null}
        {/* Unknown, or not for this role. */}
        <Route path="*" element={user ? <Navigate to="/" replace /> : null} />
      </Route>
    </Routes>
  );
}
