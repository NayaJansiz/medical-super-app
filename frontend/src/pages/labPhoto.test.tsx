import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import { failed, fakeServer, patient, renderApp } from "../test/render";
import * as picture from "../picture";

const PHOTO = "POST /assistant/lab-photo";
const signedIn = {
  "GET /me": { status: 200, body: patient },
  "GET /assistant/record-access": { status: 200, body: { allowed: false } },
};
const row = (
  name: string,
  value: number,
  low: number | null,
  high: number,
) => ({
  name,
  value,
  unit: "g/dL",
  low,
  high,
});
const report = (results: object[], unread = 0) => ({
  status: 200,
  body: { results, unread },
});

/** jsdom has no canvas, so the picture itself is tested in e2e/. */
async function choosePhoto() {
  vi.spyOn(picture, "openPicture").mockResolvedValue(new Image());
  const toJpeg = vi.spyOn(picture, "toJpeg").mockReturnValue("anything");
  renderApp("/assistant");
  await userEvent.upload(
    await screen.findByLabelText("Choose a photo", { selector: "input" }),
    new File(["x"], "report.jpg", { type: "image/jpeg" }),
  );
  return toJpeg;
}

test("the person checks the numbers, and only what is outside is explained", async () => {
  const server = fakeServer({
    ...signedIn,
    [PHOTO]: report(
      [row("Hemoglobin", 102, 12, 16), row("Glucose", 90, 70, 100)],
      1,
    ),
    "POST /assistant/chat": failed(500, "GENERIC"),
  });
  const toJpeg = await choosePhoto();
  const sent = () => server.calls.filter((call) => call.key === PHOTO);
  const read = await screen.findByRole("button", { name: "Read the numbers" });
  expect(sent()).toHaveLength(0);
  await userEvent.click(read);

  const field = await screen.findByRole("spinbutton", { name: /Hemoglobin/ });
  expect(toJpeg.mock.calls[0][1]).toBe(0.2);
  expect(screen.getByText("Above the printed range")).toBeVisible();
  expect(screen.getByText(/could not be read: 1\./)).toBeVisible();
  // The point was lost in the photo.
  await userEvent.clear(field);
  await userEvent.type(field, "10.2");
  expect(screen.getByText("Below the printed range")).toBeVisible();
  await userEvent.click(
    screen.getByRole("button", { name: "Explain these results" }),
  );
  const asked = server.calls[server.calls.length - 1].body as {
    question: string;
  };
  expect(asked.question).toBe(
    "What can these lab results mean?\nHemoglobin 10.2 g/dL (below the printed range, 12 to 16)",
  );
});

test("numbers inside their range do not mean that all is well", async () => {
  fakeServer({ ...signedIn, [PHOTO]: report([row("Glucose", 100, 70, 100)]) });
  await choosePhoto();
  await userEvent.click(
    await screen.findByRole("button", { name: "Read the numbers" }),
  );
  expect(
    await screen.findByText(/does not mean that everything is fine/),
  ).toBeVisible();
  expect(
    screen.queryByRole("button", { name: "Explain these results" }),
  ).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Remove Glucose" }));
  expect(screen.queryByLabelText(/Glucose/)).toBeNull();
});

test.each([
  ["DAILY_LIMIT", 429, /all the questions for today/],
  ["ASSISTANT_UNAVAILABLE", 503, /could not be read right now/],
])("%s is explained and the photo stays", async (code, status, text) => {
  fakeServer({ ...signedIn, [PHOTO]: failed(status, code) });
  await choosePhoto();
  await userEvent.click(
    await screen.findByRole("button", { name: "Read the numbers" }),
  );
  expect(await screen.findByText(text)).toBeVisible();
  expect(
    screen.getByRole("button", { name: "Read the numbers" }),
  ).toBeEnabled();
});

test("a file that is not a picture is refused", async () => {
  fakeServer(signedIn);
  vi.spyOn(picture, "openPicture").mockRejectedValue(new Error("no"));
  renderApp("/assistant");
  await userEvent.upload(
    await screen.findByLabelText("Choose a photo", { selector: "input" }),
    new File(["x"], "report.jpg", { type: "image/jpeg" }),
  );
  expect(await screen.findByText(/could not be opened/)).toBeVisible();
});

test("too many results for one question are not cut off silently", async () => {
  const many = Array.from({ length: 20 }, (_, i) =>
    row(`Test ${i}`, 5, 10, 20),
  );
  fakeServer({ ...signedIn, [PHOTO]: report(many) });
  await choosePhoto();
  await userEvent.click(
    await screen.findByRole("button", { name: "Read the numbers" }),
  );
  expect(await screen.findByText(/too much for one question/)).toBeVisible();
  expect(
    screen.getByRole("button", { name: "Explain these results" }),
  ).toBeDisabled();
});
