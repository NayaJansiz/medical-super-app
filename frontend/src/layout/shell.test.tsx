import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import * as api from "../api/client";
import type { Role } from "../api/types";
import i18n from "../i18n";
import { failed, fakeServer, patient, renderApp } from "../test/render";

function signedInAs(role: Role, consents: unknown[] = []) {
  return fakeServer({
    "GET /me": { status: 200, body: { ...patient, role } },
    "GET /consents": { status: 200, body: consents },
    "GET /appointments?limit=200&offset=0": { status: 200, body: [] },
  });
}

const menu = async () =>
  within(await screen.findByRole("navigation"))
    .getAllByRole("link")
    .map((link) => link.getAttribute("href"));

const consent = (doctor: string, status = "active") => ({
  id: `${doctor}-${status}`,
  grantee_user_id: doctor,
  grantee_name: `Dr ${doctor}`,
  expires_at: "2030-01-01T00:00:00Z",
  status,
});

test("a patient's menu has their record pages", async () => {
  signedInAs("patient");
  renderApp();
  expect(await menu()).toEqual([
    "/",
    "/visits",
    "/profile",
    "/consents",
    "/access",
  ]);
});

test("a doctor's menu has visits and times, not the patient's pages", async () => {
  const server = signedInAs("doctor");
  server.replies["GET /doctors/me/slots"] = { status: 200, body: [] };
  renderApp("/profile");
  expect(await menu()).toEqual([
    "/",
    "/visits",
    "/invoices",
    "/times",
    "/drugs",
  ]);
  expect(await screen.findByText(/no free times to book/)).toBeVisible();
  expect(server.calls.map((call) => call.key)).not.toContain(
    "GET /patients/me/profile",
  );
});

test.each<[Role, string[]]>([
  ["clinic_admin", ["/"]],
  ["pharmacist", ["/", "/drugs"]],
  ["student", ["/"]],
  ["lab_staff", ["/"]],
  ["super_admin", ["/", "/drugs"]],
])(
  "a %s gets neither the menu entry nor the page of a patient",
  async (role, entries) => {
    const server = signedInAs(role);
    renderApp("/profile");
    expect(await menu()).toEqual(entries);
    if (role !== "pharmacist" && role !== "super_admin") {
      expect(await screen.findByText(/nothing here for you yet/)).toBeVisible();
    }
    expect(server.calls.map((call) => call.key)).toEqual(["GET /me"]);
  },
);

test("home counts doctors, not consents, and ignores ended ones", async () => {
  signedInAs("patient", [
    consent("a"),
    { ...consent("a"), id: "second", expires_at: "2031-05-01T00:00:00Z" },
    consent("b"),
    consent("c", "revoked"),
    consent("d", "expired"),
  ]);
  renderApp();
  expect(await screen.findByText(/with 2 doctors/)).toBeVisible();
  // The same doctor twice: shown once, with the later date.
  expect(screen.getAllByText("Dr a")).toHaveLength(1);
  expect(screen.getByText("Until 1 May 2031")).toBeVisible();
  expect(screen.queryByText("Dr c")).toBeNull();
});

test.each([
  [0, "ما عم تشارك ملفك مع أي طبيب."],
  [1, "عم تشارك ملفك مع طبيب واحد."],
  [2, "عم تشارك ملفك مع طبيبين."],
  [3, "عم تشارك ملفك مع ٣ أطباء."],
  [11, "عم تشارك ملفك مع ١١ طبيباً."],
])("Arabic uses the right plural and digits for %i", async (count, text) => {
  await i18n.changeLanguage("ar");
  signedInAs(
    "patient",
    Array.from({ length: count }, (_, index) => consent(`doctor-${index}`)),
  );
  renderApp();
  expect(await screen.findByText(text)).toBeVisible();
});

test("switching language turns the page around and keeps the page", async () => {
  signedInAs("patient");
  renderApp("/consents");
  await screen.findByRole("heading", { level: 1 });
  await userEvent.click(screen.getByRole("button", { name: "العربية" }));
  expect(document.documentElement).toHaveAttribute("dir", "rtl");
  expect(document.documentElement).toHaveAttribute("lang", "ar");
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
    "مين بيقدر يشوف ملفي",
  );
});

test("opening a page moves focus to it and names the tab", async () => {
  signedInAs("patient");
  renderApp();
  await userEvent.click(
    await screen.findByRole("link", { name: /Who can see my record/ }),
  );
  await screen.findByRole("heading", { level: 1, name: /Who can see/ });
  expect(screen.getByRole("main")).toHaveFocus();
  expect(document.title).toBe("Who can see my record | Medical Records");
});

test("a page that crashes leaves the menu working", async () => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  const server = signedInAs("patient");
  server.replies["GET /patients/me/profile"] = failed(404, "NOT_FOUND");
  // Not a list: the page breaks while drawing it.
  vi.spyOn(api, "listConsents").mockResolvedValue({ length: 1 } as never);
  renderApp("/consents");
  expect(await screen.findByText(/This page could not open/)).toBeVisible();
  await userEvent.click(
    screen.getByRole("link", { name: /My health profile$/ }),
  );
  expect(await screen.findByLabelText("Allergies")).toBeVisible();
});
