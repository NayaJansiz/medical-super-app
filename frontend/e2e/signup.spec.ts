import { expect, test } from "@playwright/test";

import ar from "../src/i18n/ar.json" with { type: "json" };
import en from "../src/i18n/en.json" with { type: "json" };
import { PASSWORD } from "./people";

test("a new doctor in Arabic: sign up, log in, open times for patients", async ({
  page,
}, testInfo) => {
  // A retry must not meet the account made by the first attempt.
  const email = `new-doctor-${testInfo.retry}@demo.example`;

  await page.goto("/register");
  await page.getByRole("button", { name: en.common.arabic }).click();
  await page.getByLabel(ar.fields.fullName).fill("طبيب تجريبي");
  await page.getByLabel(ar.fields.email).fill(email);
  await page.getByLabel(ar.fields.password).fill(PASSWORD);
  await page
    .getByLabel(ar.fields.role)
    .selectOption({ label: ar.roles.doctor });
  await page.getByRole("button", { name: ar.register.submit }).click();

  await expect(page.getByText(ar.login.accountCreated)).toBeVisible();
  await page.getByLabel(ar.fields.email).fill(email);
  await page.getByLabel(ar.fields.password).fill(PASSWORD);
  await page.getByRole("button", { name: ar.login.submit }).click();

  await page.getByRole("link", { name: ar.home.openTimes }).click();
  await expect(page.getByText(ar.times.specialtyFirst)).toBeVisible();
  await page.getByLabel(ar.times.specialty).fill("قلبية");
  await page.getByRole("button", { name: ar.times.saveSpecialty }).click();
  await expect(
    page.getByRole("heading", { name: ar.times.addTitle }),
  ).toBeVisible();
});
