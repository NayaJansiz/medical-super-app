import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import type { AssistantReply } from "../api/types";
import { failed, fakeServer, patient, renderApp } from "../test/render";

const ACCESS = "/assistant/record-access";
const signedIn = {
  "GET /me": { status: 200, body: patient },
  [`GET ${ACCESS}`]: { status: 200, body: { allowed: false } },
};
const CHAT = "POST /assistant/chat";

const answered: AssistantReply = {
  outcome: "answered",
  text: "Rest and drink water. [1]",
  language: "en",
  citations: [
    {
      number: 1,
      id: "fever",
      title: "Fever",
      source: "Test source",
      url: "https://medlineplus.gov/fever.html",
      verified: false,
    },
  ],
  unverified: true,
  emergency_categories: [],
  used_record: false,
  action: null,
};
const escalated: AssistantReply = {
  outcome: "escalated",
  text: "Go to the emergency department now.",
  language: "en",
  citations: [],
  unverified: true,
  emergency_categories: ["chest_pain"],
  used_record: false,
  action: null,
};

async function ask(text: string) {
  await userEvent.type(await screen.findByLabelText("Your question"), text);
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
}

test("an answer shows its sources and that no clinician reviewed it", async () => {
  const server = fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: answered },
  });
  renderApp("/assistant");
  await ask("  What helps with a fever? ");
  expect(await screen.findByText(answered.text)).toBeVisible();
  expect(screen.getByText("Not reviewed by a clinician")).toBeVisible();
  expect(screen.getByText("Test source")).toBeVisible();
  expect(screen.getByRole("link", { name: "Fever" })).toHaveAttribute(
    "href",
    "https://medlineplus.gov/fever.html",
  );
  expect(screen.getByLabelText("Your question")).toHaveValue("");
  expect(server.calls[server.calls.length - 1].body).toEqual({
    question: "What helps with a fever?",
    history: [],
  });
});

test("the next question carries the conversation, which reads from top to bottom", async () => {
  const server = fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: answered },
  });
  renderApp("/assistant");
  await ask("What helps with a fever?");
  await screen.findByText(answered.text);
  const second = { ...answered, text: "Children need more rest. [1]" };
  server.replies[CHAT] = { status: 200, body: second };
  await ask("And for children?");
  const later = await screen.findByText(second.text);

  expect(server.calls[server.calls.length - 1].body).toEqual({
    question: "And for children?",
    history: [{ question: "What helps with a fever?", answer: answered.text }],
  });
  const earlier = screen.getByText(answered.text);
  const box = screen.getByLabelText("Your question");
  for (const [above, below] of [
    [earlier, later],
    [later, box],
  ])
    expect(
      above.compareDocumentPosition(below) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
});

test("starting over forgets the conversation", async () => {
  const server = fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: answered },
  });
  renderApp("/assistant");
  await ask("Fever?");
  await screen.findByText(answered.text);
  await userEvent.click(screen.getByRole("button", { name: "Start over" }));
  await ask("Cough?");
  await screen.findByText(answered.text);
  expect(server.calls[server.calls.length - 1].body).toMatchObject({
    history: [],
  });
});

test("when the assistant asks back, its question comes first and has no label", async () => {
  const body = {
    ...answered,
    outcome: "asked",
    text: "Since when?\n\nIf this is an emergency, call.",
    citations: [],
  };
  fakeServer({ ...signedIn, [CHAT]: { status: 200, body } });
  renderApp("/assistant");
  await ask("My belly hurts");
  expect(await screen.findByText("Since when?")).toBeVisible();
  expect(screen.getByText("If this is an emergency, call.")).toBeVisible();
  expect(screen.queryByText("Not reviewed by a clinician")).toBeNull();
});

test("a source without a page is not a link", async () => {
  const citations = [{ ...answered.citations[0], url: null }];
  fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: { ...answered, citations } },
  });
  renderApp("/assistant");
  await ask("Fever?");
  expect(await screen.findByText("Fever")).toBeVisible();
  expect(screen.queryByRole("link", { name: "Fever" })).toBeNull();
});

test("a verified answer has no warning label", async () => {
  fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: { ...answered, unverified: false } },
  });
  renderApp("/assistant");
  await ask("Fever?");
  await screen.findByText(answered.text);
  expect(screen.queryByText("Not reviewed by a clinician")).toBeNull();
});

test("an emergency comes before everything and stays after the next question", async () => {
  const server = fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: escalated },
  });
  renderApp("/assistant");
  await ask("Chest pain");
  const banner = await screen.findByRole("alert");
  expect(banner).toHaveTextContent("This may be an emergency");
  expect(banner).toHaveTextContent(escalated.text);
  expect(banner).toHaveFocus();
  expect(screen.getByRole("main").firstElementChild).toContainElement(banner);
  const title = screen.getByRole("heading", { level: 1 });
  expect(
    banner.compareDocumentPosition(title) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();

  server.replies[CHAT] = { status: 200, body: answered };
  await ask("Fever?");
  await screen.findByText(answered.text);
  expect(screen.getByRole("alert")).toBe(banner);
  // Typing the next question must not be interrupted by the old banner.
  expect(banner).not.toHaveFocus();

  await userEvent.click(screen.getByRole("button", { name: "Start over" }));
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText(answered.text)).toBeNull();
});

test.each([
  ["offline" as const, "Cannot reach the server"],
  [failed(429, "RATE_LIMITED"), "as many questions as allowed"],
  [failed(500, "INTERNAL_ERROR"), "Something went wrong"],
])(
  "a failure (%#) keeps the question and still says what to do in an emergency",
  async (reply, message) => {
    fakeServer({ ...signedIn, [CHAT]: reply });
    renderApp("/assistant");
    await ask("Is this serious?");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(message);
    expect(alert).toHaveTextContent("Call your local emergency number");
    expect(screen.getByLabelText("Your question")).toHaveValue(
      "Is this serious?",
    );
  },
);

test("an unavailable assistant shows the server's words without a label", async () => {
  const text = "Not available right now.\n\nIf this is an emergency, call.";
  fakeServer({
    ...signedIn,
    [CHAT]: {
      status: 200,
      body: { ...answered, outcome: "unavailable", text, citations: [] },
    },
  });
  renderApp("/assistant");
  await ask("Fever?");
  expect(await screen.findByText(/If this is an emergency/)).toBeVisible();
  expect(screen.queryByText("Not reviewed by a clinician")).toBeNull();
});

test("an Arabic answer reads right to left on an English screen", async () => {
  const text = "اشرب ماء وارتاح.";
  fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: { ...answered, language: "ar", text } },
  });
  renderApp("/assistant");
  await ask("شو بعمل؟{Enter}");
  const reply = await screen.findByText(text);
  expect(reply).toHaveAttribute("dir", "rtl");
  expect(reply).toHaveAttribute("lang", "ar");
});

test("an example question can be asked with one press", async () => {
  const server = fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: answered },
  });
  renderApp("/assistant");
  await userEvent.click(
    await screen.findByRole("button", { name: "What helps with a fever?" }),
  );
  await screen.findByText(answered.text);
  expect(server.calls.filter((call) => call.key === CHAT)).toHaveLength(1);
});

test("the assistant is not in the menu until it is switched on", async () => {
  fakeServer(signedIn);
  renderApp("/assistant");
  await waitFor(() => expect(screen.getByRole("navigation")).toBeVisible());
  expect(screen.queryByRole("link", { name: /assistant/i })).toBeNull();
});

test.each([
  [true, 1],
  [false, 0],
])(
  "Home links to it only when it can answer (%s)",
  async (available, links) => {
    const server = fakeServer({
      ...signedIn,
      "GET /assistant/status": { status: 200, body: { available } },
      "GET /consents": { status: 200, body: [] },
      "GET /appointments?limit=200&offset=0": { status: 200, body: [] },
    });
    renderApp("/");
    await waitFor(() =>
      expect(server.calls.map((call) => call.key)).toContain(
        "GET /assistant/status",
      ),
    );
    await screen.findByRole("link", { name: "Open medicines" });
    await waitFor(() =>
      expect(
        screen.queryAllByRole("link", { name: "Ask the assistant" }),
      ).toHaveLength(links),
    );
  },
);

test("a patient can let the assistant use their record, and stop it", async () => {
  const server = fakeServer({
    ...signedIn,
    [`PUT ${ACCESS}`]: { status: 200, body: { allowed: true } },
  });
  renderApp("/assistant");
  const choice = await screen.findByRole("switch", { name: "Use my record" });
  expect(choice).not.toBeChecked();
  expect(screen.getByText(/without your name/)).toBeVisible();

  await userEvent.click(choice);
  await waitFor(() => expect(choice).toBeChecked());
  expect(server.calls[server.calls.length - 1].body).toEqual({ allowed: true });

  server.replies[`PUT ${ACCESS}`] = { status: 200, body: { allowed: false } };
  await userEvent.click(choice);
  await waitFor(() => expect(choice).not.toBeChecked());
});

test("without a profile it says what to do first", async () => {
  fakeServer({
    ...signedIn,
    [`PUT ${ACCESS}`]: failed(409, "PROFILE_REQUIRED"),
  });
  renderApp("/assistant");
  const choice = await screen.findByRole("switch", { name: "Use my record" });
  await userEvent.click(choice);
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Fill in your health profile first");
  expect(choice).not.toBeChecked();
  expect(screen.getByRole("link", { name: "Open my profile" })).toHaveAttribute(
    "href",
    "/profile",
  );
});

test("an answer says when it used the record", async () => {
  const body = { ...answered, used_record: true };
  fakeServer({ ...signedIn, [CHAT]: { status: 200, body } });
  renderApp("/assistant");
  await ask("Fever?");
  expect(await screen.findByText("Used your record")).toBeVisible();
});

test("a doctor has no such choice", async () => {
  fakeServer({
    ...signedIn,
    "GET /me": { status: 200, body: { ...patient, role: "doctor" } },
  });
  renderApp("/assistant");
  await screen.findByLabelText("Your question");
  expect(screen.queryByRole("switch")).toBeNull();
});

const step = (action: AssistantReply["action"]): AssistantReply => ({
  ...answered,
  outcome: "action",
  text: "Is this right?\n\nIn an emergency, call.",
  citations: [],
  action,
});
const READINGS = "POST /patients/me/readings";
const pressure = (value: number) =>
  step({ type: "save_reading", kind: "blood_pressure", value, diastolic: 100 });

test("a reading is saved only after the tap, and a dangerous one gets advice", async () => {
  const server = fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: pressure(190) },
    [READINGS]: {
      status: 201,
      body: {
        id: "r1",
        kind: "blood_pressure",
        value: 190,
        diastolic: 100,
        measured_at: new Date().toISOString(),
        flag: "pressure_very_high",
      },
    },
  });
  renderApp("/assistant");
  await ask("save my pressure 190 over 100");
  expect(await screen.findByText("190/100")).toBeVisible();
  const saved = () => server.calls.filter((call) => call.key === READINGS);
  expect(saved()).toHaveLength(0);
  await userEvent.click(screen.getByRole("button", { name: "Yes, save it" }));
  expect(await screen.findByText("Reading saved.")).toBeVisible();
  expect(screen.getByText(/emergency department now/)).toBeVisible();
  expect(saved()).toHaveLength(1);
  expect(saved()[0].body).toMatchObject({ value: 190, diastolic: 100 });
  expect(screen.queryByRole("button", { name: "Yes, save it" })).toBeNull();
});

test("after a correction only the new number can be saved", async () => {
  const server = fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: pressure(135) },
  });
  renderApp("/assistant");
  await ask("save 135/100");
  await screen.findByText("135/100");
  server.replies[CHAT] = { status: 200, body: pressure(145) };
  await ask("no, 145");
  await screen.findByText("145/100");
  expect(screen.getAllByRole("button", { name: "Yes, save it" })).toHaveLength(
    1,
  );
});

test("a patient without a profile is sent to make one", async () => {
  fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: pressure(135) },
    [READINGS]: failed(409, "PROFILE_REQUIRED"),
  });
  renderApp("/assistant");
  await ask("save 135/100");
  await userEvent.click(
    await screen.findByRole("button", { name: "Yes, save it" }),
  );
  expect(
    await screen.findByRole("link", { name: "Open my profile" }),
  ).toHaveAttribute("href", "/profile");
});

test("a free time is booked with one tap", async () => {
  const visit = (slot_id: string, doctor_name: string) => ({
    slot_id,
    doctor_name,
    specialty: "Cardiology",
    starts_at: new Date(Date.now() + 86_400_000).toISOString(),
  });
  const server = fakeServer({
    ...signedIn,
    [CHAT]: {
      status: 200,
      body: step({
        type: "book_visit",
        visits: [visit("s1", "Samer"), visit("s2", "Lina")],
      }),
    },
    "POST /appointments": { status: 201, body: { id: "a1", slot_id: "s2" } },
  });
  renderApp("/assistant");
  await ask("book me a heart doctor");
  await screen.findByText("Lina");
  await userEvent.click(
    screen.getAllByRole("button", { name: /^Ask for|^Request/ })[1],
  );
  expect(
    await screen.findByRole("link", { name: "Open my visits" }),
  ).toBeVisible();
  expect(screen.queryByText("Samer")).toBeNull();
  expect(server.calls[server.calls.length - 1].body).toEqual({ slot_id: "s2" });
});

test("it opens the health card", async () => {
  fakeServer({
    ...signedIn,
    [CHAT]: { status: 200, body: step({ type: "open_page", page: "card" }) },
  });
  renderApp("/assistant");
  await ask("show my card");
  expect(
    await screen.findByRole("link", { name: "Open my health card" }),
  ).toHaveAttribute("href", "/card");
});
