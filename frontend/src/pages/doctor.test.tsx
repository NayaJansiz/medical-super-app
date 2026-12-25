import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import type { Appointment, Slot } from "../api/types";
import { dateInput } from "../i18n/format";
import { planSlots } from "../slots";
import { failed, fakeServer, patient, renderApp } from "../test/render";
import { splitDoctorVisits } from "../visits";

const at = (hours: number) =>
  new Date(Date.now() + hours * 3_600_000).toISOString();

const visit = (
  id: string,
  status: Appointment["status"],
  hours: number,
): Appointment => ({
  id,
  status,
  slot_id: `s-${id}`,
  starts_at: at(hours),
  ends_at: at(hours + 0.5),
  doctor_id: "d1",
  doctor_name: "Dr Sample",
  specialty: "Heart care",
  patient_name: `Patient ${id}`,
  jitsi_url: status === "confirmed" ? "https://video.example/room" : null,
  created_at: at(-100),
});

const slot = (id: string, hours: number, is_booked = false): Slot => ({
  id,
  doctor_id: "d1",
  starts_at: at(hours),
  ends_at: at(hours + 0.5),
  is_booked,
});

const LIST = "GET /appointments?limit=200&offset=0";
const PROFILE = "GET /doctors/me/profile";
const SLOTS = "GET /doctors/me/slots";
const profile = { id: "d1", full_name: "Dr Sample", specialty: "Heart care" };

const asDoctor = (more: Parameters<typeof fakeServer>[0] = {}) =>
  fakeServer({
    "GET /me": { status: 200, body: { ...patient, role: "doctor" } },
    [LIST]: { status: 200, body: [] },
    [PROFILE]: { status: 200, body: profile },
    [SLOTS]: { status: 200, body: [] },
    ...more,
  });

test("visits are sorted by what the doctor has to do", () => {
  const groups = splitDoctorVisits(
    [
      visit("asked", "requested", 5),
      visit("asked-too-late", "requested", -0.25),
      visit("running", "confirmed", -0.25),
      visit("next", "confirmed", 5),
      visit("over", "confirmed", -5),
      visit("done", "completed", -9),
      visit("off", "cancelled", 5),
    ],
    Date.now(),
  );
  const ids = Object.fromEntries(
    Object.entries(groups).map(([name, list]) => [name, list.map((v) => v.id)]),
  );
  expect(ids).toEqual({
    waiting: ["asked"],
    upcoming: ["running", "next"],
    toFinish: ["over"],
    past: ["asked-too-late", "off", "done"],
  });
});

test.each([
  ["09:00", "10:00", 30, 2],
  ["09:00", "10:10", 30, 2], // the last one would not fit
  ["09:00", "09:15", 15, 1],
  ["09:00", "09:14", 15, 0],
  ["10:00", "09:00", 30, 0],
  ["", "09:00", 30, 0],
])("from %s to %s by %i minutes gives %i times", (from, to, minutes, count) => {
  const plan = planSlots("2030-01-05", from, to, minutes);
  expect(plan).toHaveLength(count);
  for (const { starts_at, ends_at } of plan) {
    expect(+new Date(ends_at) - +new Date(starts_at)).toBe(minutes * 60_000);
  }
});

test("a new doctor saves a specialty first, then can add times", async () => {
  const { calls } = asDoctor({
    [PROFILE]: failed(404, "NOT_FOUND"),
    "PUT /doctors/me/profile": { status: 200, body: profile },
  });
  renderApp("/times");

  await userEvent.type(
    await screen.findByLabelText("Your specialty"),
    " Heart care ",
  );
  expect(screen.queryByLabelText("Date")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Save specialty" }));

  expect(await screen.findByLabelText("Date")).toBeInTheDocument();
  expect(calls.find((c) => c.key.startsWith("PUT"))?.body).toEqual({
    specialty: "Heart care",
  });
});

test("adding times sends each one and says which overlapped", async () => {
  const { calls, replies } = asDoctor({
    "POST /doctors/me/slots": failed(409, "SLOT_OVERLAP"),
  });
  renderApp("/times");

  await userEvent.click(
    await screen.findByRole("button", { name: "Add 6 times" }),
  );
  expect(await screen.findByText(/No times were added/)).toHaveTextContent(
    "6 were skipped",
  );

  replies["POST /doctors/me/slots"] = { status: 201, body: slot("n", 24) };
  replies[SLOTS] = { status: 200, body: [slot("n", 24)] };
  await userEvent.click(screen.getByRole("button", { name: "Add 6 times" }));
  expect(await screen.findByText("6 times added.")).toBeInTheDocument();
  expect(
    await screen.findByRole("button", { name: "Remove" }),
  ).toBeInTheDocument();

  const day = dateInput(1);
  expect(calls.filter((c) => c.key.startsWith("POST"))[0].body).toEqual({
    starts_at: new Date(`${day}T09:00`).toISOString(),
    ends_at: new Date(`${day}T09:30`).toISOString(),
  });
});

test("a booked time cannot be removed; one with history says why", async () => {
  asDoctor({
    [SLOTS]: { status: 200, body: [slot("a", 24, true), slot("b", 25)] },
    "DELETE /doctors/me/slots/b": failed(409, "SLOT_HAS_APPOINTMENTS"),
  });
  renderApp("/times");

  expect(await screen.findByText("Booked")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Remove" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, remove it" }));
  expect(await screen.findByText(/This time had a visit/)).toBeInTheDocument();
});

test("confirming a request moves it to the coming visits with a link", async () => {
  const { replies } = asDoctor({
    [LIST]: { status: 200, body: [visit("a", "requested", 48)] },
    "POST /appointments/a/confirm": {
      status: 200,
      body: visit("a", "confirmed", 48),
    },
  });
  renderApp("/visits");

  expect(await screen.findByText("Patient a")).toBeInTheDocument();
  replies[LIST] = { status: 200, body: [visit("a", "confirmed", 48)] };
  await userEvent.click(screen.getByRole("button", { name: "Confirm" }));

  expect(
    await screen.findByRole("link", { name: "Join by video" }),
  ).toHaveAttribute("href", "https://video.example/room");
  expect(
    screen.queryByRole("heading", { name: "Waiting for your answer" }),
  ).not.toBeInTheDocument();
});

test("declining asks first; a request cancelled meanwhile is explained", async () => {
  const { calls, replies } = asDoctor({
    [LIST]: { status: 200, body: [visit("a", "requested", 48)] },
    "POST /appointments/a/cancel": failed(409, "INVALID_TRANSITION"),
  });
  renderApp("/visits");

  await userEvent.click(await screen.findByRole("button", { name: "Decline" }));
  expect(calls.some((c) => c.key.startsWith("POST"))).toBe(false);
  replies[LIST] = { status: 200, body: [visit("a", "cancelled", 48)] };
  await userEvent.click(
    screen.getByRole("button", { name: "Yes, decline it" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent("already changed");
  expect(await screen.findByText(/Cancelled$/)).toBeInTheDocument();
});

test("a visit in progress can be joined or completed, not cancelled", async () => {
  const { calls } = asDoctor({
    [LIST]: { status: 200, body: [visit("a", "confirmed", -0.25)] },
    "POST /appointments/a/complete": {
      status: 200,
      body: visit("a", "completed", -0.25),
    },
  });
  renderApp("/visits");

  await screen.findByRole("link", { name: "Join by video" });
  expect(
    screen.queryByRole("button", { name: "Cancel visit" }),
  ).not.toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: "Mark as completed" }),
  );
  await userEvent.click(
    screen.getByRole("button", { name: "Yes, it is completed" }),
  );
  await waitFor(() =>
    expect(calls.map((c) => c.key)).toContain("POST /appointments/a/complete"),
  );
});

test("home shows the next confirmed visit and what is waiting", async () => {
  asDoctor({
    [LIST]: {
      status: 200,
      body: [visit("soon", "requested", 24), visit("later", "confirmed", 48)],
    },
    [SLOTS]: { status: 200, body: [slot("a", 24, true), slot("b", 25)] },
  });
  renderApp();

  const panel = (await screen.findByText("Patient later")).closest("section");
  expect(within(panel!).getByText("Confirmed")).toBeInTheDocument();
  expect(screen.getByText(/^1 request is waiting/)).toBeInTheDocument();
  expect(
    await screen.findByText("You have 1 free time to book."),
  ).toBeInTheDocument();
});

test("a long history is read to the end, so new visits are not lost", async () => {
  const old = Array.from({ length: 200 }, (_, i) =>
    visit(`${i}`, "completed", i - 1000),
  );
  asDoctor({
    [LIST]: { status: 200, body: old },
    "GET /appointments?limit=200&offset=200": {
      status: 200,
      body: [visit("new", "requested", 24)],
    },
  });
  renderApp("/visits");
  expect(
    await screen.findByRole("button", { name: "Confirm" }),
  ).toBeInTheDocument();
});
