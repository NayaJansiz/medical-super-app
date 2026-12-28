import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import * as api from "../api/client";
import { queryKeys } from "../api/query";
import { ApiError, type LoginBody, type User } from "../api/types";
import { eraseCopy, readCopy } from "../offlineCopy";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  /** Set when we could not find out who is signed in, e.g. no network. */
  error: Error | null;
  retry: () => void;
  /** True after the server ended a session, until the next sign-in. */
  sessionEnded: boolean;
  login: (body: LoginBody) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

async function fetchCurrentUser(): Promise<User | null> {
  try {
    return await api.me();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [sessionEnded, setSessionEnded] = useState(false);
  const me = useQuery({
    queryKey: queryKeys.me,
    queryFn: fetchCurrentUser,
    staleTime: Infinity,
  });
  const { refetch } = me;

  // Drops everything the last person loaded, so nobody else can see it.
  const setUser = useCallback(
    (user: User | null) => {
      eraseCopy();
      queryClient.removeQueries({
        predicate: (query) => query.queryKey[0] !== queryKeys.me[0],
      });
      queryClient.getMutationCache().clear();
      queryClient.setQueryData(queryKeys.me, user);
    },
    [queryClient],
  );

  useEffect(() => {
    api.setSessionEndedHandler(() => {
      setSessionEnded(true);
      setUser(null);
    });
    return () => api.setSessionEndedHandler(() => undefined);
  }, [setUser]);

  // The session ended while the app was closed, or someone else signed in.
  const signedIn = me.data;
  useEffect(() => {
    if (signedIn === undefined) return;
    if (signedIn?.id !== readCopy()?.userId) eraseCopy();
  }, [signedIn]);

  const login = useCallback(
    async (body: LoginBody) => {
      await api.login(body);
      const user = await api.me();
      setSessionEnded(false);
      setUser(user);
    },
    [setUser],
  );

  // If this fails the person is still signed in, so the screen must say so.
  const logout = useCallback(async () => {
    // First, so it is gone even when the server cannot be reached.
    eraseCopy();
    try {
      await api.logout();
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) throw error;
    }
    setSessionEnded(false);
    setUser(null);
  }, [setUser]);

  const value = useMemo(
    () => ({
      user: me.data ?? null,
      loading: me.isPending,
      error: me.error,
      retry: () => void refetch(),
      sessionEnded,
      login,
      logout,
    }),
    [me.data, me.isPending, me.error, refetch, sessionEnded, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}
