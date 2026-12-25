import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import type { Appointment, Invoice } from "../api/types";
import { readAmount } from "../invoices";
import { failed, fakeServer, patient, renderApp } from "../test/render";

const visit = (id: string, status: Appointment["status"]): Appointment => ({
  id,
  status,
  slot_id: `s-${id}`,
  starts_at: "2026-01-05T09:00:00Z",
  ends_at: "2026-01-05T09:30:00Z",
  doctor_id: "d1",
  doctor_name: "Dr Sample",
  specialty: "Heart care",
  patient_name: `Patient ${id}`,
  jitsi_url: null,
  created_at: "2026-01-01T09:00:00Z",
});

const invoice = (id: string, status: Invoice["status"]): Invoice => ({
  id: `i-${id}`,
  appointment_id: id,
  status,
  amount: 50000,
  currency: "SYP",
  description: null,
  doctor_name: "Dr Sample",
  patient_name: `Patient ${id}`,
  issued_at: "2026-01-05T10:00:00Z",
  paid_at: status === "paid" ? "2026-01-06T10:00:00Z" : null,
});

const VISITS = "GET /appointments?limit=200&offset=0";
const ok = (body: unknown) => ({ status: 200, body });

const asDoctor = (visits: Appointment[], invoices: Invoice[]) =>
  fakeServer({
    "GET /me": ok({ ...patient, role: "doctor" }),
    [VISITS]: ok(visits),
    "GET /invoices": ok(invoices),
    "GET /payments": ok([]),
  });

test.each([
  ["50000", 50000],
  [" 50,000 ", 50000],
  ["٥٠٬٠٠٠", 50000],
  ["1000000000", 1_000_000_000],
  ["1000000001", null],
  ["12.50", null], // never read as 1250
  ["1,5", null],
  ["0", null],
  ["-5", null],
  ["", null],
])("the amount %j is read as %s", (typed, amount) => {
  expect(readAmount(typed)).toBe(amount);
});

test("only completed visits without an invoice can be invoiced", async () => {
  const { calls, replies } = asDoctor(
    [visit("a", "completed"), visit("b", "completed"), visit("c", "confirmed")],
    [invoice("b", "issued")],
  );
  replies["POST /invoices"] = { status: 201, body: invoice("a", "issued") };
  renderApp("/invoices");

  await userEvent.click(
    await screen.findByRole("button", { name: "Write invoice" }),
  );
  await userEvent.click(screen.getByRole("button", { name: "Send invoice" }));
  expect(screen.getByRole("alert")).toHaveTextContent("whole amount");
  expect(calls.some((c) => c.key.startsWith("POST"))).toBe(false);

  await userEvent.type(screen.getByLabelText("Amount"), "50,000");
  replies["GET /invoices"] = ok([
    invoice("a", "issued"),
    invoice("b", "issued"),
  ]);
  await userEvent.click(
    screen.getByRole("button", { name: /^Send invoice for SYP.50,000$/ }),
  );

  expect(
    await screen.findByText(/No completed visits are missing/),
  ).toBeInTheDocument();
  expect(calls.find((c) => c.key === "POST /invoices")?.body).toEqual({
    appointment_id: "a",
    amount: 50000,
    currency: "SYP",
    description: null,
  });
});

test("cash is recorded after a second step and joins the payments", async () => {
  const { calls, replies } = asDoctor(
    [visit("a", "completed")],
    [invoice("a", "issued")],
  );
  replies["POST /invoices/i-a/pay"] = ok(invoice("a", "paid"));
  renderApp("/invoices");

  await userEvent.click(
    await screen.findByRole("button", { name: "Cash received" }),
  );
  expect(calls.some((c) => c.key.startsWith("POST"))).toBe(false);

  replies["GET /invoices"] = ok([invoice("a", "paid")]);
  replies["GET /payments"] = ok([
    {
      id: "p1",
      invoice_id: "i-a",
      amount: 50000,
      currency: "SYP",
      method: "cash",
      created_at: "2026-01-06T10:00:00Z",
    },
  ]);
  await userEvent.click(
    screen.getByRole("button", { name: "Yes, paid in full" }),
  );
  expect(await screen.findByText(/^Cash, 6 January 2026/)).toBeInTheDocument();
  expect(screen.getByText("Patient a")).toBeInTheDocument();
  await waitFor(() =>
    expect(screen.queryByText("Not paid yet")).not.toBeInTheDocument(),
  );
});

test("an invoice paid in another window is explained", async () => {
  const { replies } = asDoctor([], [invoice("a", "issued")]);
  replies["POST /invoices/i-a/pay"] = failed(409, "ALREADY_PAID");
  renderApp("/invoices");
  await userEvent.click(
    await screen.findByRole("button", { name: "Cash received" }),
  );
  await userEvent.click(
    screen.getByRole("button", { name: "Yes, paid in full" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "already marked as paid",
  );
});

test("a patient sees invoices but cannot mark them as paid", async () => {
  fakeServer({
    "GET /me": ok(patient),
    "GET /invoices": ok([invoice("a", "issued"), invoice("b", "paid")]),
  });
  renderApp("/visits/invoices");
  expect(await screen.findByText("Not paid yet")).toBeInTheDocument();
  expect(screen.getByText("Paid on 6 January 2026")).toBeInTheDocument();
  expect(screen.getAllByText("Dr Sample")).toHaveLength(2);
  expect(
    screen.queryByRole("button", { name: "Cash received" }),
  ).not.toBeInTheDocument();
});
