import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import { failed, fakeServer, patient, renderApp } from "../test/render";

const VISITS = "GET /appointments?limit=200&offset=0";
const PROFILE = "GET /patients/me/profile";
const profile = {
  id: "00000000-0000-0000-0000-000000000002",
  allergies: "Penicillin",
  surgeries: "  ",
  medical_history: "الربو",
  medication_history: null,
  updated_at: "2026-01-05T12:00:00Z",
};
const visit = (id: number, status: string) => ({
  id: `v${id}`,
  status,
  starts_at: `2026-02-0${id}T09:00:00Z`,
  ends_at: `2026-02-0${id}T09:30:00Z`,
  doctor_name: `Doctor ${id}`,
  specialty: "Heart care",
});

function open(replies: Parameters<typeof fakeServer>[0]) {
  const server = fakeServer({
    "GET /me": { status: 200, body: patient },
    [PROFILE]: { status: 200, body: profile },
    [VISITS]: { status: 200, body: [] },
    ...replies,
  });
  renderApp("/card");
  return server;
}

test("the card shows what was written, in both languages, with its date", async () => {
  open({});
  const card = within(await screen.findByRole("article"));
  expect(card.getByText("Test Patient")).toBeVisible();
  expect(card.getByText("Penicillin")).toBeVisible();
  expect(card.getByText("الربو")).toBeVisible();
  expect(card.getByText("Allergies")).toBeVisible();
  expect(card.getByText("الحساسية")).toBeVisible();
  expect(card.getByText(/last changed on 5 January 2026/)).toBeVisible();
});

test("an empty part says not recorded, never none", async () => {
  open({ [PROFILE]: failed(404, "NOT_FOUND") });
  const card = within(await screen.findByRole("article"));
  // Four written parts and the visits.
  expect(card.getAllByText("Not recorded")).toHaveLength(5);
  expect(card.getAllByText("غير مسجّل")).toHaveLength(5);
  expect(card.queryByText(/last changed/)).toBeNull();
});

test("only the latest five completed visits are listed, newest first", async () => {
  const done = [1, 2, 3, 4, 5, 6].map((id) => visit(id, "completed"));
  open({
    [VISITS]: {
      status: 200,
      body: [...done, visit(7, "cancelled"), visit(8, "confirmed")],
    },
  });
  await screen.findByRole("article");
  expect(screen.getAllByText(/^Doctor \d$/).map((e) => e.textContent)).toEqual(
    [6, 5, 4, 3, 2].map((id) => `Doctor ${id}`),
  );
});

test.each([PROFILE, VISITS])(
  "no half card when %s fails, and trying again brings it",
  async (call) => {
    const server = open({ [call]: failed(500, "INTERNAL_ERROR") });
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.queryByRole("article")).toBeNull();
    server.replies[call] = {
      status: 200,
      body: call === VISITS ? [] : profile,
    };
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("article")).toBeVisible();
  },
);

test("it can be printed", async () => {
  const print = vi.fn();
  vi.stubGlobal("print", print);
  open({});
  await userEvent.click(
    await screen.findByRole("button", { name: "Print or save as PDF" }),
  );
  expect(print).toHaveBeenCalledOnce();
});
