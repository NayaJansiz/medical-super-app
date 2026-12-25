import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { failed, fakeServer, patient, renderApp } from "../test/render";

const signedIn = { "GET /me": { status: 200, body: patient } };
const PROFILE = "/patients/me/profile";
const profile = {
  id: "00000000-0000-0000-0000-000000000002",
  allergies: "Penicillin",
  surgeries: null,
  medical_history: null,
  medication_history: null,
  updated_at: "2026-01-01T00:00:00Z",
};

test("a patient with no profile yet gets empty boxes, and all four are sent", async () => {
  const server = fakeServer({
    ...signedIn,
    [`GET ${PROFILE}`]: failed(404, "NOT_FOUND"),
    [`PUT ${PROFILE}`]: { status: 200, body: profile },
  });
  renderApp("/profile");
  await userEvent.type(await screen.findByLabelText("Allergies"), "Penicillin");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText("Health profile saved.")).toBeVisible();
  expect(server.calls[server.calls.length - 1]).toEqual({
    key: `PUT ${PROFILE}`,
    body: {
      allergies: "Penicillin",
      surgeries: null,
      medical_history: null,
      medication_history: null,
    },
  });
});

test("if the profile cannot load there are no boxes that could erase it", async () => {
  fakeServer({
    ...signedIn,
    [`GET ${PROFILE}`]: failed(500, "INTERNAL_ERROR"),
  });
  renderApp("/profile");
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(screen.queryByLabelText("Allergies")).toBeNull();
});

test("a failed save keeps what was typed", async () => {
  fakeServer({
    ...signedIn,
    [`GET ${PROFILE}`]: { status: 200, body: profile },
    [`PUT ${PROFILE}`]: "offline",
  });
  renderApp("/profile");
  await userEvent.type(await screen.findByLabelText("Allergies"), ", nuts");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(screen.getByLabelText("Allergies")).toHaveValue("Penicillin, nuts");
});

test("the profile is loaded again on every visit, never from an old copy", async () => {
  const server = fakeServer({
    ...signedIn,
    [`GET ${PROFILE}`]: { status: 200, body: profile },
  });
  renderApp("/profile");
  await screen.findByLabelText("Allergies");
  await userEvent.click(screen.getByRole("link", { name: /Home/ }));
  server.replies[`GET ${PROFILE}`] = {
    status: 200,
    body: { ...profile, allergies: "Edited by the doctor" },
  };
  await userEvent.click(
    await screen.findByRole("link", { name: /My health profile$/ }),
  );
  expect(await screen.findByLabelText("Allergies")).toHaveValue(
    "Edited by the doctor",
  );
});

test("taking back access needs a second press and refreshes the list", async () => {
  const consent = {
    id: "c1",
    grantee_name: "Dr Test",
    scope: "records:read",
    expires_at: "2030-01-01T00:00:00Z",
    status: "active",
  };
  const server = fakeServer({
    ...signedIn,
    "GET /consents": { status: 200, body: [consent] },
    "POST /consents/c1/revoke": { status: 200, body: consent },
  });
  renderApp("/consents");
  await userEvent.click(
    await screen.findByRole("button", { name: "Remove access" }),
  );
  expect(server.calls.some((call) => call.key.startsWith("POST"))).toBe(false);

  server.replies["GET /consents"] = {
    status: 200,
    body: [{ ...consent, status: "revoked" }],
  };
  await userEvent.click(
    screen.getByRole("button", { name: "Yes, remove access" }),
  );
  expect(await screen.findByText("Removed")).toBeVisible();
});
