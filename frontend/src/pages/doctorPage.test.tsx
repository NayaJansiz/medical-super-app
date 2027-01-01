import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { failed, fakeServer, patient, renderApp } from "../test/render";

const PAGE = "POST /assistant/doctor-page";
const reply = {
  outcome: "asked",
  text: "Since when?",
  language: "en",
  citations: [],
  unverified: true,
  emergency_categories: [],
  used_record: false,
  action: null,
};
const replies = {
  "GET /me": { status: 200, body: patient },
  "GET /assistant/record-access": { status: 200, body: { allowed: false } },
  "POST /assistant/chat": { status: 200, body: reply },
  [PAGE]: {
    status: 200,
    body: { story: ["Headache."], questions: ["Do I need a test?"] },
  },
  "GET /patients/me/profile": {
    status: 200,
    body: {
      id: "p1",
      allergies: "Penicillin",
      medication_history: null,
      medical_history: null,
      surgeries: null,
      updated_at: "2027-01-01T08:00:00Z",
    },
  },
  "GET /patients/me/readings": {
    status: 200,
    body: [140, 139, 138, 137].map((value) => ({
      id: `r${value}`,
      kind: "blood_pressure",
      value,
      diastolic: 90,
      measured_at: "2027-01-01T08:00:00Z",
      flag: null,
    })),
  },
};

async function makePage() {
  renderApp("/assistant");
  await userEvent.type(
    await screen.findByLabelText("Your question"),
    "my head hurts",
  );
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
  await userEvent.click(
    await screen.findByRole("button", { name: "Make the page" }),
  );
}

test("the page has the story, the questions and the record, and can be corrected", async () => {
  const server = fakeServer(replies);
  await makePage();
  const story = await screen.findByLabelText("What I feel");
  expect(story).toHaveValue("Headache.");
  expect(screen.getByLabelText("What I want to ask")).toHaveValue(
    "Do I need a test?",
  );
  expect(await screen.findByText("Penicillin")).toBeVisible();
  expect(screen.getAllByText("Not recorded")).toHaveLength(3);
  expect(screen.getByText("140/90")).toBeVisible();
  expect(screen.queryByText("137/90")).toBeNull();
  expect(server.calls.find((call) => call.key === PAGE)?.body).toEqual({
    history: [{ question: "my head hurts", answer: "Since when?" }],
    language: "en",
  });

  await userEvent.type(story, " Since Monday.");
  // The copy that is printed.
  expect(
    screen.getByText("Headache. Since Monday.", { selector: "p" }),
  ).toBeInTheDocument();

  await userEvent.click(
    screen.getByRole("button", { name: "Back to the conversation" }),
  );
  expect(screen.getByRole("heading", { name: "my head hurts" })).toBeVisible();
});

test("without the record it cannot be printed as if nothing were known", async () => {
  fakeServer({
    ...replies,
    "GET /patients/me/profile": failed(500, "GENERIC"),
  });
  await makePage();
  await screen.findByLabelText("What I feel");
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(screen.queryByText("Not recorded")).toBeNull();
  expect(
    screen.getByRole("button", { name: "Print or save as PDF" }),
  ).toBeDisabled();
});

test("an empty page and an error both say so", async () => {
  const server = fakeServer({
    ...replies,
    [PAGE]: { status: 200, body: { story: [], questions: [] } },
  });
  await makePage();
  expect(
    await screen.findByText(/nothing about your health to write down/),
  ).toBeVisible();
  server.replies[PAGE] = failed(503, "ASSISTANT_UNAVAILABLE");
  await userEvent.click(screen.getByRole("button", { name: "Make the page" }));
  expect(
    await screen.findByText(/could not be written right now/),
  ).toBeVisible();
});
