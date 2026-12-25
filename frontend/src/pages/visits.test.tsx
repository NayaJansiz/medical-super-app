import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import type { AccessEntry, Appointment } from "../api/types";
import { failed, fakeServer, patient, renderApp } from "../test/render";
import { splitVisits } from "../visits";

const HOUR = 3_600_000;
const at = (hours: number) => new Date(Date.now() + hours * HOUR).toISOString();

const doctor = { id: "d1", full_name: "Dr Sample", specialty: "Heart care" };
const other = { id: "d2", full_name: "Dr Other", specialty: "Skin care" };

const slot = (id: string, hours: number) => ({
  id,
  doctor_id: "d1",
  starts_at: at(hours),
  ends_at: at(hours + 0.5),
  is_booked: false,
});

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
  patient_name: "Test Patient",
  jitsi_url: status === "confirmed" ? "https://video.example/room" : null,
  created_at: at(-100),
});

const entry = (id: string, more: Partial<AccessEntry> = {}): AccessEntry => ({
  id,
  at: at(-1),
  actor_id: "u2",
  actor_name: `Reader ${id}`,
  action: "profile.read",
  resource_type: "patient_profile",
  resource_id: null,
  patient_id: "p1",
  outcome: "allowed",
  detail: null,
  ...more,
});

const LIST = "GET /appointments?limit=200&offset=0";
const LOG = (offset: number) =>
  `GET /audit-logs/me?others_only=true&limit=20&offset=${offset}`;

const signedIn = (more: Parameters<typeof fakeServer>[0]) =>
  fakeServer({
    "GET /me": { status: 200, body: patient },
    "GET /doctors": { status: 200, body: [doctor, other] },
    "GET /doctors/d1/slots": { status: 200, body: [slot("s1", 48)] },
    [LIST]: { status: 200, body: [] },
    ...more,
  });

test("a visit stays upcoming until it ends, soonest first", () => {
  const { upcoming, past } = splitVisits(
    [
      visit("later", "requested", 50),
      visit("running", "confirmed", -0.25),
      visit("cancelled", "cancelled", 5),
      visit("unanswered", "requested", -5),
    ],
    Date.now(),
  );
  expect(upcoming.map((v) => v.id)).toEqual(["running", "later"]);
  expect(past.map((v) => v.id)).toEqual(["cancelled", "unanswered"]);
});

test("find a doctor, pick a time and ask for the visit", async () => {
  const { calls, replies } = signedIn({
    "POST /appointments": { status: 201, body: visit("a1", "requested", 48) },
  });
  renderApp("/visits/new");

  await userEvent.type(await screen.findByRole("searchbox"), "heart");
  expect(screen.queryByText("Dr Other")).not.toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: "See times, Dr Sample" }),
  );

  expect(
    await screen.findByRole("button", { name: "Choose a time first" }),
  ).toBeDisabled();
  await userEvent.click(screen.getByRole("radio"));
  replies[LIST] = { status: 200, body: [visit("a1", "requested", 48)] };
  await userEvent.click(screen.getByRole("button", { name: /^Ask for/ }));

  expect(
    await screen.findByText("Waiting for the doctor to confirm"),
  ).toBeInTheDocument();
  expect(screen.getByText("Request sent to the doctor.")).toBeInTheDocument();
  expect(calls.find((c) => c.key === "POST /appointments")?.body).toEqual({
    slot_id: "s1",
  });
});

test("a time taken by someone else disappears and is explained", async () => {
  const { replies } = signedIn({
    "GET /doctors/d1/slots": {
      status: 200,
      body: [slot("s1", 48), slot("s2", 49)],
    },
    "POST /appointments": failed(409, "SLOT_UNAVAILABLE"),
  });
  renderApp("/visits/new?doctor=d1");

  await userEvent.click((await screen.findAllByRole("radio"))[0]);
  replies["GET /doctors/d1/slots"] = { status: 200, body: [slot("s2", 49)] };
  await userEvent.click(screen.getByRole("button", { name: /^Ask for/ }));

  expect(
    await screen.findByText(/Someone just took this time/),
  ).toBeInTheDocument();
  await waitFor(() => expect(screen.getAllByRole("radio")).toHaveLength(1));
  expect(screen.getByRole("radio")).not.toBeChecked();
});

test("booking without a health profile points to the profile page", async () => {
  signedIn({ "POST /appointments": failed(409, "PROFILE_REQUIRED") });
  renderApp("/visits/new?doctor=d1");

  await userEvent.click(await screen.findByRole("radio"));
  await userEvent.click(screen.getByRole("button", { name: /^Ask for/ }));

  const alert = await screen.findByRole("alert");
  expect(within(alert).getByRole("link")).toHaveAttribute("href", "/profile");
});

test("cancelling asks first, then reloads the list", async () => {
  const { calls, replies } = signedIn({
    [LIST]: { status: 200, body: [visit("a1", "confirmed", 48)] },
    "POST /appointments/a1/cancel": {
      status: 200,
      body: visit("a1", "cancelled", 48),
    },
  });
  renderApp("/visits");

  expect(
    await screen.findByRole("link", { name: "Join by video" }),
  ).toHaveAttribute("href", "https://video.example/room");
  await userEvent.click(screen.getByRole("button", { name: "Cancel visit" }));
  expect(calls.some((c) => c.key.startsWith("POST"))).toBe(false);

  replies[LIST] = { status: 200, body: [visit("a1", "cancelled", 48)] };
  await userEvent.click(screen.getByRole("button", { name: "Yes, cancel it" }));
  expect(await screen.findByText("No visits coming up.")).toBeInTheDocument();
  expect(screen.getByText(/Cancelled$/)).toBeInTheDocument();
});

test("a visit that has started can be joined but not cancelled", async () => {
  signedIn({
    [LIST]: { status: 200, body: [visit("a1", "confirmed", -0.25)] },
  });
  renderApp("/visits");

  expect(
    await screen.findByRole("link", { name: "Join by video" }),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Cancel visit" }),
  ).not.toBeInTheDocument();
});

test("home opens with the next visit", async () => {
  signedIn({
    "GET /consents": { status: 200, body: [] },
    [LIST]: {
      status: 200,
      body: [visit("late", "requested", 90), visit("soon", "confirmed", 48)],
    },
  });
  renderApp();

  expect(await screen.findByText(/Confirmed$/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "See my visits" })).toHaveAttribute(
    "href",
    "/visits",
  );
});

test("the access log shows blocked tries, unknown actions and older pages", async () => {
  const first = Array.from({ length: 20 }, (_, i) => entry(`${i}`));
  first[0] = entry("0", { outcome: "denied" });
  first[1] = entry("1", { action: "brand.new" });
  signedIn({
    [LOG(0)]: { status: 200, body: first },
    // Entry 19 moved here because a new one arrived meanwhile.
    [LOG(20)]: { status: 200, body: [entry("19"), entry("20")] },
  });
  renderApp("/access");

  expect(
    await screen.findByText("Blocked: this person had no access"),
  ).toBeInTheDocument();
  expect(screen.getByText("Another part of the record")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Show older" }));
  expect(await screen.findByText("Reader 20")).toBeInTheDocument();
  expect(screen.getAllByText("Reader 19")).toHaveLength(1);
  expect(
    screen.queryByRole("button", { name: "Show older" }),
  ).not.toBeInTheDocument();
});
