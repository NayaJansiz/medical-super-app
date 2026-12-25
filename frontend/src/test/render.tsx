import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";

import { createQueryClient } from "../api/query";
import type { User } from "../api/types";
import App from "../App";
import { ToastProvider } from "../components/Toasts";
import { AuthProvider } from "../auth/AuthContext";

export const patient: User = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "patient@example.test",
  full_name: "Test Patient",
  role: "patient",
};

type Reply = { status: number; body?: unknown } | "offline";

export const failed = (status: number, code: string): Reply => ({
  status,
  body: { error: { code, message: code, details: null } },
});

/**
 * A fake server: "METHOD /path" to a reply. Replies can be changed during a
 * test. A call with no reply fails the test loudly instead of hanging.
 */
export function fakeServer(replies: Record<string, Reply>) {
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", (url: string, init: RequestInit = {}) => {
    const key = `${init.method ?? "GET"} ${url.replace("/api/v1", "")}`;
    calls.push({
      key,
      body: typeof init.body === "string" ? JSON.parse(init.body) : undefined,
    });
    const reply = replies[key];
    if (!reply) throw new Error(`No fake reply for ${key}`);
    if (reply === "offline") return Promise.reject(new TypeError("offline"));
    const body = reply.status === 204 ? null : JSON.stringify(reply.body);
    return Promise.resolve(new Response(body, { status: reply.status }));
  });
  return { replies, calls };
}

export function renderApp(path = "/") {
  const queryClient = createQueryClient();
  // Same rules as the real app, without waiting between attempts.
  queryClient.setDefaultOptions({
    ...queryClient.getDefaultOptions(),
    queries: { ...queryClient.getDefaultOptions().queries, retryDelay: 0 },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <ToastProvider>
            <App />
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { queryClient };
}
