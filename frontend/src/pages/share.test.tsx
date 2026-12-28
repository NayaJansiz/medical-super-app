import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import { failed, fakeServer, patient, renderApp } from "../test/render";

const LIST = "GET /card-shares";
const MAKE = "POST /card-shares";
const OPEN = "POST /card-shares/open";
const TOKEN = "a-random-code";
const share = {
  id: "s1",
  created_at: "2030-01-01T09:00:00Z",
  expires_at: "2030-01-02T09:00:00Z",
};
const card = {
  full_name: "Test Patient",
  allergies: "Penicillin",
  medical_history: null,
  medication_history: null,
  surgeries: null,
  updated_at: "2026-01-05T12:00:00Z",
  visits: [],
  expires_at: share.expires_at,
};
const signedIn = {
  "GET /me": { status: 200, body: patient },
  [LIST]: { status: 200, body: [] },
};
const QR = "QR code that opens your health card";

test("a patient makes a code, copies its link and cancels it", async () => {
  const user = userEvent.setup();
  const server = fakeServer({
    ...signedIn,
    [MAKE]: { status: 201, body: { ...share, token: TOKEN } },
    "POST /card-shares/s1/revoke": { status: 204 },
  });
  renderApp("/card/share");
  await user.selectOptions(await screen.findByLabelText("It works for"), "1");
  server.replies[LIST] = { status: 200, body: [share] };
  await user.click(screen.getByRole("button", { name: "Make a code" }));

  expect(await screen.findByRole("img", { name: QR })).toBeVisible();
  expect(server.calls.find((call) => call.key === MAKE)?.body).toEqual({
    hours: 1,
  });
  const copy = vi.spyOn(navigator.clipboard, "writeText");
  await user.click(screen.getByRole("button", { name: "Copy the link" }));
  // After "#", so that browsers keep it to themselves.
  expect(copy).toHaveBeenCalledWith(`${window.location.origin}/c#${TOKEN}`);

  await user.click(
    await screen.findByRole("button", { name: "Cancel the code" }),
  );
  server.replies[LIST] = { status: 200, body: [] };
  await user.click(screen.getByRole("button", { name: "Yes, cancel it" }));
  expect(await screen.findByText("No codes work right now.")).toBeVisible();
  // A dead code must not stay on the screen.
  expect(screen.queryByRole("img", { name: QR })).toBeNull();
});

test.each([
  ["PROFILE_REQUIRED", /Save your health profile first/],
  ["TOO_MANY_CODES", /You have 5 codes that still work/],
])("%s is explained", async (code, text) => {
  fakeServer({ ...signedIn, [MAKE]: failed(409, code) });
  renderApp("/card/share");
  await userEvent.click(
    await screen.findByRole("button", { name: "Make a code" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(text);
});

test("someone without an account opens the card, and it loads once", async () => {
  const server = fakeServer({
    "GET /me": failed(401, "NOT_AUTHENTICATED"),
    [OPEN]: { status: 200, body: card },
  });
  renderApp(`/c#${TOKEN}`);
  expect(await screen.findByText("Penicillin")).toBeVisible();
  window.dispatchEvent(new Event("focus"));
  window.dispatchEvent(new Event("online"));
  const opened = server.calls.filter((call) => call.key === OPEN);
  expect(opened.map((call) => call.body)).toEqual([{ token: TOKEN }]);
  expect(screen.queryByRole("navigation")).toBeNull();
});

test("a code that ended says so, and is not tried again", async () => {
  const server = fakeServer({
    "GET /me": failed(401, "NOT_AUTHENTICATED"),
    [OPEN]: failed(404, "NOT_FOUND"),
  });
  renderApp(`/c#${TOKEN}`);
  expect(await screen.findByText("This code does not work")).toBeVisible();
  expect(server.calls.filter((call) => call.key === OPEN)).toHaveLength(1);
  expect(screen.queryByRole("article")).toBeNull();
});

test("a link without a code asks the server nothing", async () => {
  const server = fakeServer({ "GET /me": failed(401, "NOT_AUTHENTICATED") });
  renderApp("/c");
  expect(await screen.findByText("This code does not work")).toBeVisible();
  await waitFor(() => expect(server.calls.length).toBeGreaterThan(0));
  expect(server.calls.map((call) => call.key)).not.toContain(OPEN);
});

test("no network can be tried again", async () => {
  const server = fakeServer({
    "GET /me": failed(401, "NOT_AUTHENTICATED"),
    [OPEN]: "offline",
  });
  renderApp(`/c#${TOKEN}`);
  expect(await screen.findByRole("alert")).toBeVisible();
  server.replies[OPEN] = { status: 200, body: card };
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Penicillin")).toBeVisible();
});

test("the patient's log says when a code was used", async () => {
  const entry = (id: string, outcome: string) => ({
    id,
    outcome,
    action: "card.open",
    actor_name: null,
    at: share.created_at,
  });
  fakeServer({
    ...signedIn,
    "GET /audit-logs/me?others_only=true&limit=20&offset=0": {
      status: 200,
      body: [entry("1", "denied"), entry("2", "success")],
    },
  });
  renderApp("/access");
  expect(await screen.findAllByText("Someone with your QR code")).toHaveLength(
    2,
  );
  expect(screen.getAllByText(/the code had ended/)).toHaveLength(1);
});
