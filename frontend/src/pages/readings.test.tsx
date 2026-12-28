import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { failed, fakeServer, patient, renderApp } from "../test/render";

const MINE = "/patients/me/readings";
const ago = (hours: number) =>
  new Date(Date.now() - hours * 3_600_000).toISOString();
const reading = (over: object) => ({
  id: "r1",
  kind: "blood_pressure",
  value: 120,
  diastolic: 80,
  measured_at: ago(1),
  flag: null,
  ...over,
});
const high = reading({
  id: "r2",
  value: 190,
  diastolic: 100,
  flag: "pressure_very_high",
});
const me = { "GET /me": { status: 200, body: patient } };
const doctor = {
  "GET /me": { status: 200, body: { ...patient, role: "doctor" } },
};
const list = (...body: object[]) => ({ status: 200, body });

test("a patient saves a blood pressure and gets advice when it is very high", async () => {
  const server = fakeServer({
    ...me,
    [`GET ${MINE}`]: list(),
    [`POST ${MINE}`]: { status: 201, body: high },
  });
  renderApp("/readings");
  await screen.findByText("No readings yet.");
  await userEvent.type(screen.getByLabelText("Upper number (mmHg)"), "190");
  await userEvent.type(screen.getByLabelText("Lower number (mmHg)"), "100");
  server.replies[`GET ${MINE}`] = list(high);
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  const advice = within(await screen.findByRole("alert"));
  expect(advice.getByText(/emergency department now/)).toBeVisible();
  expect(advice.getByText(/Do not wait for your doctor/)).toBeVisible();
  expect(screen.getByText("190/100")).toBeVisible();
  const sent = server.calls.find((call) => call.key === `POST ${MINE}`)?.body;
  expect(sent).toMatchObject({
    kind: "blood_pressure",
    value: 190,
    diastolic: 100,
  });
});

test("weight has one number, and no lower number is sent", async () => {
  const server = fakeServer({
    ...me,
    [`GET ${MINE}`]: list(),
    [`POST ${MINE}`]: failed(400, "VALIDATION_ERROR"),
  });
  renderApp("/readings");
  await userEvent.selectOptions(
    await screen.findByLabelText("What did you measure?"),
    "weight",
  );
  expect(screen.queryByLabelText("Lower number (mmHg)")).toBeNull();
  await userEvent.type(screen.getByLabelText("Weight (kg)"), "70.5");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText(/Check the numbers/)).toBeVisible();
  // What was typed is still there.
  expect(screen.getByLabelText("Weight (kg)")).toHaveValue(70.5);
  const sent = server.calls.find((call) => call.key === `POST ${MINE}`)?.body;
  expect(sent).toMatchObject({ kind: "weight", value: 70.5, diastolic: null });
});

test.each([
  ["a newer reading is fine", [reading({ measured_at: ago(0) }), high]],
  ["it is more than a day old", [{ ...high, measured_at: ago(25) }]],
])("no advice when %s", async (_, readings) => {
  fakeServer({ ...me, [`GET ${MINE}`]: list(...readings) });
  renderApp("/readings");
  expect(await screen.findByText("Very high blood pressure")).toBeVisible();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("a patient removes a reading after confirming", async () => {
  const server = fakeServer({
    ...me,
    [`GET ${MINE}`]: list(high),
    [`DELETE ${MINE}/r2`]: { status: 204 },
  });
  renderApp("/readings");
  await userEvent.click(await screen.findByRole("button", { name: "Remove" }));
  server.replies[`GET ${MINE}`] = list();
  await userEvent.click(screen.getByRole("button", { name: "Yes, remove it" }));
  expect(await screen.findByText("No readings yet.")).toBeVisible();
});

test("a doctor sees who needs attention and every sharing patient once", async () => {
  const consent = (id: string, patient_id: string, expires_at: string) => ({
    id,
    patient_id,
    patient_name: `Patient ${patient_id}`,
    scope: "records:read",
    expires_at,
  });
  fakeServer({
    ...doctor,
    "GET /readings/attention": list({
      patient_id: "p1",
      patient_name: "Patient p1",
      readings: [high],
    }),
    "GET /consents/received": list(
      consent("c1", "p1", "2027-01-05T00:00:00Z"),
      consent("c2", "p1", "2027-02-05T00:00:00Z"),
      consent("c3", "p2", "2027-01-05T00:00:00Z"),
    ),
  });
  renderApp("/patients");
  expect(await screen.findByText("Very high blood pressure")).toBeVisible();
  expect(await screen.findByText("Patient p2")).toBeVisible();
  expect(screen.getAllByText("Patient p1")).toHaveLength(2);
  expect(screen.getByText("Shared until 5 February 2027")).toBeVisible();
});

test("a doctor reads one patient and cannot change anything", async () => {
  const server = fakeServer({
    ...doctor,
    "GET /patients/p1/readings": {
      status: 200,
      body: { patient_name: "Sami Test", readings: [high] },
    },
  });
  renderApp("/patients/p1");
  expect(
    await screen.findByRole("heading", { name: "Sami Test" }),
  ).toBeVisible();
  expect(screen.getByText("190/100")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Remove" })).toBeNull();
  expect(server.calls.map((call) => call.key)).toContain(
    "GET /patients/p1/readings",
  );
});

test("after the access ended, nothing is shown", async () => {
  fakeServer({
    ...doctor,
    "GET /patients/p1/readings": failed(404, "NOT_FOUND"),
  });
  renderApp("/patients/p1");
  expect(await screen.findByText(/can no longer see/)).toBeVisible();
});
