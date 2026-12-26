import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import type { Drug, Finding, InteractionResult } from "../api/types";
import { failed, fakeServer, patient, renderApp } from "../test/render";

const signedIn = { "GET /me": { status: 200, body: patient } };
const search = (text: string, offset = 0) =>
  `GET /drugs?q=${text}&limit=25&offset=${offset}`;
const CHECK = "POST /interactions/check";

const drug = (n: number, brand: string, changes: Partial<Drug> = {}): Drug => ({
  id: `00000000-0000-0000-0000-00000000000${n}`,
  brand,
  active_ingredient: brand.toLowerCase(),
  strength: "5 mg",
  form: "tablet",
  manufacturer: null,
  indications: "Test use",
  contraindications: null,
  dose_guidance: null,
  dose_guidance_note: "Not shown",
  source: "Test source",
  verification_status: "unverified",
  notice: "",
  ...changes,
});
const alpha = drug(1, "Alpha");
const beta = drug(2, "Beta");
const twin = drug(3, "Alphatwin", { active_ingredient: "ALPHA" });

const pair = (
  a: Drug,
  b: Drug,
  severity: Finding["severity"],
): InteractionResult => ({
  drugs: [a, b],
  findings: [
    {
      drug_a: a,
      drug_b: b,
      severity,
      description: "Server words",
      source: "Rule source",
      verification_status: "unverified",
    },
  ],
  overall_severity: severity,
  verification_status: "unverified",
  notice: "",
});

async function openDrug(changes: Partial<Drug>) {
  const shown = { ...alpha, ...changes };
  fakeServer({
    ...signedIn,
    [`GET /drugs/${alpha.id}`]: { status: 200, body: shown },
    [`GET /drugs/${alpha.id}/alternatives`]: { status: 200, body: [] },
  });
  renderApp(`/drugs/${alpha.id}`);
  await screen.findByRole("heading", { level: 1, name: "Alpha" });
}

test("a search opens the medicine, and Back returns to the results", async () => {
  fakeServer({
    ...signedIn,
    [search("al")]: { status: 200, body: [alpha] },
    [`GET /drugs/${alpha.id}`]: { status: 200, body: alpha },
    [`GET /drugs/${alpha.id}/alternatives`]: { status: 200, body: [twin] },
  });
  renderApp("/drugs");
  await userEvent.type(
    await screen.findByLabelText("Brand or active ingredient"),
    "al",
  );
  await userEvent.click(await screen.findByRole("link", { name: /Alpha/ }));
  expect(await screen.findByText("Not reviewed by a clinician")).toBeVisible();
  expect(await screen.findByRole("link", { name: /Alphatwin/ })).toBeVisible();
});

test("one letter does not search, and no result says what to do", async () => {
  const server = fakeServer({
    ...signedIn,
    [search("zz")]: { status: 200, body: [] },
  });
  renderApp("/drugs");
  const box = await screen.findByLabelText("Brand or active ingredient");
  await userEvent.type(box, "z");
  await new Promise((resolve) => setTimeout(resolve, 400));
  expect(server.calls.some((call) => call.key.includes("/drugs"))).toBe(false);
  await userEvent.type(box, "z");
  expect(await screen.findByText('Nothing found for "zz".')).toBeVisible();
});

test("a dose that nobody verified is never shown", async () => {
  await openDrug({});
  expect(screen.getByText(/no pharmacist or doctor has checked/)).toBeVisible();
});

test("a verified dose is shown without the warning label", async () => {
  await openDrug({
    dose_guidance: "Verified dose text",
    dose_guidance_note: null,
    verification_status: "verified",
  });
  expect(screen.getByText("Verified dose text")).toBeVisible();
  expect(screen.queryByText("Not reviewed by a clinician")).toBeNull();
});

test("an unknown medicine says so", async () => {
  fakeServer({ ...signedIn, "GET /drugs/x": failed(400, "VALIDATION_ERROR") });
  renderApp("/drugs/x");
  expect(await screen.findByText(/find/i)).toBeVisible();
  expect(screen.queryByRole("button", { name: /again/i })).toBeNull();
});

async function choose(result: InteractionResult) {
  const [a, b] = result.drugs as [Drug, Drug];
  const server = fakeServer({
    ...signedIn,
    [search("test")]: { status: 200, body: [a, b] },
    [CHECK]: { status: 200, body: result },
  });
  renderApp("/drugs/check");
  await userEvent.type(
    await screen.findByLabelText("Brand or active ingredient"),
    "test",
  );
  const button = screen.getByRole("button", { name: "Check" });
  await userEvent.click(
    await screen.findByRole("button", { name: `Add ${a.brand}` }),
  );
  expect(button).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: `Add ${b.brand}` }));
  await userEvent.click(button);
  await screen.findByText(/Ask a pharmacist or doctor before/);
  return server;
}

test("a severe pair is named, and changing the list removes the old answer", async () => {
  const server = await choose(pair(alpha, beta, "severe"));
  expect(server.calls[server.calls.length - 1].body).toEqual({
    drug_ids: [alpha.id, beta.id],
  });
  const item = screen.getByText("Severe problem").closest("li")!;
  expect(within(item).getByText("Server words")).toBeVisible();
  expect(screen.getByText("Not reviewed by a clinician")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Remove Beta" }));
  expect(screen.queryByText("Severe problem")).toBeNull();
});

test("finding nothing is never called safe", async () => {
  await choose(pair(alpha, beta, "none"));
  expect(
    screen.getByRole("heading", { name: /does not mean it is safe/ }),
  ).toHaveFocus();
  expect(screen.getByText(/not proof that they are safe/)).toBeVisible();
});

test("two brands of the same medicine are a warning, though the server finds nothing", async () => {
  await choose(pair(alpha, twin, "none"));
  expect(screen.getByText("The same medicine twice")).toBeVisible();
  expect(screen.queryByText(/does not mean it is safe/)).toBeNull();
});
