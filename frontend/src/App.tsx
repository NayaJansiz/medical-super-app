import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import { ErrorState, Skeleton } from "./components/states";
import AppShell from "./layout/AppShell";
import { pagesFor } from "./layout/pages";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import { eraseCopy, readCopy } from "./offlineCopy";
import { SHARED_CARD_PATH } from "./sharedCard";

const OfflinePage = lazy(() => import("./pages/OfflinePage"));
const SharedCardPage = lazy(() => import("./pages/SharedCardPage"));

// How long to wait for the server before showing the copy on the phone.
const SLOW_MS = 4000;

/** Until we know who is signed in, show neither the app nor the login page. */
function NotKnownYet({
  error,
  onRetry,
}: {
  error: Error | null;
  onRetry: () => void;
}) {
  const [slow, setSlow] = useState(false);
  const [copy, setCopy] = useState(readCopy);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_MS);
    return () => clearTimeout(timer);
  }, []);

  if (copy && (error || slow)) {
    return (
      <Suspense fallback={<Skeleton />}>
        <OfflinePage
          copy={copy}
          onRetry={onRetry}
          onErase={() => {
            eraseCopy();
            setCopy(null);
          }}
        />
      </Suspense>
    );
  }
  return (
    <main className="mx-auto max-w-md px-4 py-16">
      {error ? <ErrorState error={error} onRetry={onRetry} /> : <Skeleton />}
    </main>
  );
}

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

  if (loading || error) return <NotKnownYet error={error} onRetry={retry} />;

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
