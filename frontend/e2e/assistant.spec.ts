import { expect, test } from "@playwright/test";

import ar from "../src/i18n/ar.json" with { type: "json" };
import { signIn } from "./people";

test("the assistant in Arabic: every example is answered, an emergency comes first", async ({
  browser,
}) => {
  const page = await signIn(browser, "patient");
  await page.getByRole("link", { name: ar.assistant.open }).click();
  const box = page.getByLabel(ar.assistant.question);

  const { fever, sleep, throat } = ar.assistant.example;
  for (const question of [fever, sleep, throat]) {
    await page.getByRole("button", { name: question }).click();
    await expect(page.getByRole("heading", { name: question })).toBeVisible();
    await expect(page.getByText(ar.common.unverified)).toBeVisible();
    await expect(
      page.getByRole("list", { name: ar.assistant.sources }),
    ).toBeVisible();
    await page.getByRole("button", { name: ar.assistant.startOver }).click();
  }

  await box.fill("عندي حرارة");
  await page.getByRole("button", { name: ar.assistant.ask }).click();
  await expect(page.getByRole("heading", { name: "عندي حرارة" })).toBeVisible();
  // This means nothing without the message before it.
  await box.fill("وشو كمان؟");
  await page.getByRole("button", { name: ar.assistant.ask }).click();
  await expect(
    page.getByRole("list", { name: ar.assistant.sources }),
  ).toHaveCount(2);
  await expect(
    page.getByRole("heading", { name: "وشو كمان؟" }),
  ).toBeInViewport();

  await box.fill("عندي ألم بالصدر ومو قادر اتنفس");
  await page.getByRole("button", { name: ar.assistant.ask }).click();
  const banner = page.getByRole("alert");
  await expect(banner).toContainText(ar.assistant.emergency);
  await expect(banner).toBeInViewport();
  await expect(banner).toBeFocused();
});

test("the patient lets the assistant use their record, and it says so", async ({
  browser,
}) => {
  const page = await signIn(browser, "patient");
  await page.goto("/assistant");
  const choice = page.getByRole("switch", { name: ar.assistant.record.title });
  await expect(choice).not.toBeChecked();
  await choice.click();
  await expect(choice).toBeChecked();
  const question = ar.assistant.example.fever;
  await page.getByRole("button", { name: question }).click();
  await expect(page.getByText(ar.assistant.record.used)).toBeVisible();

  await page.reload();
  await expect(choice).toBeChecked();
  await choice.click();
  await expect(choice).not.toBeChecked();
  await page.getByRole("button", { name: question }).click();
  await expect(page.getByRole("heading", { name: question })).toBeVisible();
  await expect(page.getByText(ar.assistant.record.used)).toHaveCount(0);
});

test("the assistant prepares a reading, and one tap saves it", async ({
  browser,
}) => {
  const page = await signIn(browser, "patient");
  await page.goto("/assistant");
  // Sugar, because readings.spec.ts needs its blood pressure to be the newest.
  await page.getByLabel(ar.assistant.question).fill("سجل سكري ١١٠");
  await page.getByRole("button", { name: ar.assistant.ask }).click();
  await page.getByRole("button", { name: ar.assistant.step.save }).click();
  await expect(page.getByText(ar.readings.saved)).toBeVisible();

  await page.getByLabel(ar.assistant.question).fill("افتح بطاقتي");
  await page.getByRole("button", { name: ar.assistant.ask }).click();
  await page.getByRole("link", { name: ar.assistant.step.card }).click();
  await expect(page).toHaveURL(/\/card$/);
});

test("a photo of a lab report: cover the name, check the numbers, explain", async ({
  browser,
}) => {
  const page = await signIn(browser, "patient");
  await page.goto("/assistant");
  await page
    .getByLabel(ar.assistant.lab.choose)
    .setInputFiles("../backend/tests/golden/lab_photos/blood-count-en.jpg");
  // The browser's own rules for pictures let it be shown.
  const picture = page.getByRole("img", { name: ar.assistant.lab.picture });
  await expect(picture).toBeVisible();
  const sent = page.waitForRequest("**/assistant/lab-photo");
  await page.getByRole("button", { name: ar.assistant.lab.read }).click();

  // What leaves the phone is smaller than a photo, and its top is black.
  const { image } = (await sent).postDataJSON() as { image: string };
  const [top, bottom] = await page.evaluate(async (data) => {
    const copy = new Image();
    copy.src = `data:image/jpeg;base64,${data}`;
    await copy.decode();
    const canvas = document.createElement("canvas");
    canvas.width = copy.width;
    canvas.height = copy.height;
    const context = canvas.getContext("2d")!;
    context.drawImage(copy, 0, 0);
    const light = (y: number) =>
      context
        .getImageData(0, Math.round(copy.height * y), copy.width, 1)
        .data.filter((_, i) => i % 4 === 0)
        .reduce((sum, value) => sum + value, 0) / copy.width;
    return [light(0.1), light(0.5)];
  }, image);
  expect(top).toBeLessThan(10);
  expect(bottom).toBeGreaterThan(100);

  await expect(page.getByText(ar.assistant.lab.check)).toBeVisible();
  await expect(page.getByText(ar.assistant.lab.below)).toBeVisible();
  await page.getByRole("button", { name: ar.assistant.lab.explain }).click();
  await expect(page.getByRole("heading", { name: /Hemoglobin/ })).toBeVisible();
});

test("the conversation becomes one printed page for the doctor", async ({
  browser,
}) => {
  const page = await signIn(browser, "patient");
  await page.goto("/assistant");
  const question = ar.assistant.example.fever;
  await page.getByRole("button", { name: question }).click();
  await page.getByRole("button", { name: ar.assistant.doctor.make }).click();
  const story = page.getByLabel(ar.assistant.doctor.story);
  await expect(story).toHaveValue(question);
  await story.fill("حرارة من يومين");
  await expect(page.getByRole("button", { name: ar.card.print })).toBeEnabled();

  await page.emulateMedia({ media: "print" });
  await expect(page.locator("p", { hasText: "حرارة من يومين" })).toBeVisible();
  await expect(story).toBeHidden();
  await expect(page.getByText(ar.assistant.doctor.record)).toBeVisible();
  const pdf = await page.pdf({ format: "A4" });
  expect(pdf.toString("latin1").match(/\/Type \/Page\b/g)).toHaveLength(1);
});
