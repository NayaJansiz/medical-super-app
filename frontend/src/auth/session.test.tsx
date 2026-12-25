import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { queryKeys } from "../api/query";
import { failed, fakeServer, patient, renderApp } from "../test/render";

const signedIn = { "GET /me": { status: 200, body: patient } };
const signedOut = { "GET /me": failed(401, "NOT_AUTHENTICATED") };

async function signIn() {
  await userEvent.type(await screen.findByLabelText("Email"), patient.email);
  await userEvent.type(screen.getByLabelText("Password"), "synthetic-pass");
  await userEvent.click(screen.getByRole("button", { name: "Log in" }));
}

test("a visitor is sent to log in, then back to the page they wanted", async () => {
  const server = fakeServer({
    ...signedOut,
    "POST /auth/login": { status: 200, body: patient },
    "GET /consents": { status: 200, body: [] },
    "GET /appointments?limit=200&offset=0": { status: 200, body: [] },
  });
  renderApp("/consents");
  await screen.findByLabelText("Password");
  Object.assign(server.replies, signedIn);
  await signIn();
  expect(await screen.findByText(/not shared your record/)).toBeVisible();
});

test("a wrong password says so and stays on the page", async () => {
  fakeServer({
    ...signedOut,
    "POST /auth/login": failed(401, "INVALID_CREDENTIALS"),
  });
  renderApp("/login");
  await signIn();
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Wrong email or password.",
  );
});

test("no network is not shown as signed out", async () => {
  const server = fakeServer({ "GET /me": "offline" });
  renderApp("/");
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Cannot reach the server",
  );
  expect(screen.queryByLabelText("Password")).toBeNull();

  Object.assign(server.replies, signedIn);
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Welcome, Test Patient")).toBeVisible();
});

test("an ended session goes to log in, explains why and drops loaded data", async () => {
  fakeServer({
    ...signedIn,
    "GET /consents": failed(401, "NOT_AUTHENTICATED"),
  });
  const { queryClient } = renderApp("/consents");
  expect(await screen.findByText(/Your session ended/)).toBeVisible();
  expect(queryClient.getQueryData(queryKeys.consents)).toBeUndefined();
  expect(queryClient.getQueryData(queryKeys.me)).toBeNull();
});

test("logging out drops everything the last person loaded", async () => {
  fakeServer({ ...signedIn, "POST /auth/logout": { status: 204 } });
  const { queryClient } = renderApp("/");
  await screen.findByText("Welcome, Test Patient");
  queryClient.setQueryData(queryKeys.consents, []);
  await userEvent.click(screen.getByRole("button", { name: "Log out" }));
  expect(await screen.findByLabelText("Password")).toBeVisible();
  expect(queryClient.getQueryData(queryKeys.consents)).toBeUndefined();
});

test("a failed log out does not pretend to have worked", async () => {
  fakeServer({
    ...signedIn,
    "GET /consents": { status: 200, body: [] },
    "GET /appointments?limit=200&offset=0": { status: 200, body: [] },
    "POST /auth/logout": "offline",
  });
  renderApp("/");
  await userEvent.click(await screen.findByRole("button", { name: "Log out" }));
  // The home page loads fine here, so this can only be the log out message.
  expect(await screen.findByText(/Cannot reach the server/)).toBeVisible();
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Log out" })).toBeEnabled(),
  );
});
