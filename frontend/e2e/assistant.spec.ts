import { expect, test } from "@playwright/test";

import ar from "../src/i18n/ar.json" with { type: "json" };
import { signIn } from "./people";

test("the assistant in Arabic: every example is answered, an emergency comes first", async ({
  browser,
}) => {
  const page = await signIn(browser, "patient");
  await page.getByRole("link", { name: ar.assistant.open }).click();
  const box = page.getByLabel(ar.assistant.question);

  for (const question of Object.values(ar.assistant.example)) {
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
