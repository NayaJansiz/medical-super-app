import { cleanup, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import { failed, fakeServer, patient, renderApp } from "../test/render";

const VISITS = "GET /appointments?limit=200&offset=0";
const PROFILE = "GET /patients/me/profile";
const DAY = 24 * 60 * 60 * 1000;
const at = (time: number) => new Date(time).toISOString();
const profile = {
  id: "00000000-0000-0000-0000-000000000002",
  allergies: "Penicillin",
  surgeries: null,
  medical_history: null,
  medication_history: "Metformin",
  updated_at: "2026-01-05T12:00:00Z",
};
const visit = {
  id: "v1",
  status: "confirmed",
  starts_at: at(Date.now() + 2 * DAY),
  ends_at: at(Date.now() + 2 * DAY + 1_800_000),
  doctor_name: "Doctor Next",
  specialty: "Heart care",
  jitsi_url: "https://meet.example/secret-room",
};
const online = {
  "GET /me": { status: 200, body: patient },
  [PROFILE]: { status: 200, body: profile },
  [VISITS]: { status: 200, body: [visit] },
  "GET /consents": { status: 200, body: [] },
  "GET /assistant/status": { status: 200, body: { available: false } },
};
const saved = () => JSON.stringify({ ...window.localStorage });

/** Opens the home page with internet, which saves the copy, then closes it. */
async function visitOnline() {
  fakeServer({ ...online });
  renderApp("/");
  await waitFor(() => expect(saved()).toContain("Penicillin"));
  cleanup();
}

const openOffline = (path = "/") => {
  const server = fakeServer({ "GET /me": "offline" });
  renderApp(path);
  return server;
};

afterEach(() => vi.useRealTimers());

test("without internet the card, medicines and next visit are shown", async () => {
  await visitOnline();
  openOffline();
  const card = within(await screen.findByRole("article"));
  expect(card.getByText("Penicillin")).toBeVisible();
  expect(card.getByText("Metformin")).toBeVisible();
  expect(screen.getByText("Doctor Next")).toBeVisible();
  expect(screen.getByText(/copy saved on this phone on/)).toBeVisible();
});

test("the video link is not kept on the phone", async () => {
  await visitOnline();
  expect(saved()).not.toContain("secret-room");
});

test("the app comes back by itself with the connection", async () => {
  await visitOnline();
  const server = openOffline();
  await screen.findByRole("article");
  Object.assign(server.replies, online);
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Welcome, Test Patient")).toBeVisible();
});

test("the card page falls back to the copy and says so", async () => {
  await visitOnline();
  fakeServer({ ...online, [PROFILE]: "offline", [VISITS]: "offline" });
  renderApp("/card");
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(screen.getByText(/copy saved on this phone on/)).toBeVisible();
  expect(screen.getByText("Penicillin")).toBeVisible();
});

test("a saved profile change reaches the copy at once", async () => {
  await visitOnline();
  fakeServer({
    ...online,
    "PUT /patients/me/profile": {
      status: 200,
      body: { ...profile, allergies: "Aspirin" },
    },
  });
  renderApp("/profile");
  await userEvent.click(await screen.findByRole("button", { name: "Save" }));
  await waitFor(() => expect(saved()).toContain("Aspirin"));
  expect(saved()).not.toContain("Penicillin");
});

test.each([{ status: 204 }, "offline" as const])(
  "logging out erases the copy (server answer: %o)",
  async (answer) => {
    fakeServer({ ...online, "POST /auth/logout": answer });
    renderApp("/");
    await waitFor(() => expect(saved()).toContain("Penicillin"));
    await userEvent.click(screen.getByRole("button", { name: "Log out" }));
    await waitFor(() => expect(saved()).not.toContain("Penicillin"));
    expect(saved()).not.toContain(patient.full_name);
  },
);

test.each([
  ["the session ended", failed(401, "NOT_AUTHENTICATED")],
  ["someone else is signed in", { status: 200, body: { ...patient, id: "x" } }],
])("the copy is erased when %s", async (_, me) => {
  await visitOnline();
  fakeServer({ "GET /me": me });
  renderApp("/");
  await waitFor(() => expect(saved()).not.toContain("Penicillin"));
});

test("the copy can be erased without internet", async () => {
  await visitOnline();
  openOffline();
  await userEvent.click(
    await screen.findByRole("button", { name: "Erase from this phone" }),
  );
  await userEvent.click(screen.getByRole("button", { name: "Yes, erase it" }));
  expect(screen.queryByRole("article")).toBeNull();
  expect(saved()).not.toContain("Penicillin");
});

test("a copy older than 30 days is erased, not shown", async () => {
  await visitOnline();
  vi.useFakeTimers({ now: Date.now() + 31 * DAY, toFake: ["Date"] });
  openOffline();
  expect(await screen.findByText(/Cannot reach the server/)).toBeVisible();
  expect(screen.queryByRole("article")).toBeNull();
  expect(saved()).not.toContain("Penicillin");
});

test("a visit that has passed is no longer the next one", async () => {
  await visitOnline();
  vi.useFakeTimers({ now: Date.now() + 3 * DAY, toFake: ["Date"] });
  openOffline();
  await screen.findByRole("article");
  expect(screen.queryByText("Doctor Next")).toBeNull();
  expect(screen.getByText("No coming visit was saved.")).toBeVisible();
});

test("a server that takes too long also brings the copy", async () => {
  await visitOnline();
  vi.useFakeTimers({ shouldAdvanceTime: true });
  vi.stubGlobal("fetch", () => new Promise(() => undefined));
  renderApp("/");
  expect(screen.queryByRole("article")).toBeNull();
  await vi.advanceTimersByTimeAsync(4000);
  expect(await screen.findByRole("article")).toBeVisible();
});
