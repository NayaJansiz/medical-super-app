import { expect, type Browser, type Page } from "@playwright/test";

import en from "../src/i18n/en.json" with { type: "json" };
import ar from "../src/i18n/ar.json" with { type: "json" };

/** Only for the throwaway test database. */
export const PASSWORD = "synthetic-e2e-only";

/** Signs in one of the seeded people, in Arabic, in a browser of their own. */
export async function signIn(
  browser: Browser,
  role: "patient" | "doctor",
): Promise<Page> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/login");
  await page.getByRole("button", { name: en.common.arabic }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");

  await page.getByLabel(ar.fields.email).fill(`${role}@demo.example`);
  await page.getByLabel(ar.fields.password).fill(PASSWORD);
  await page.getByRole("button", { name: ar.login.submit }).click();
  await expect(page.getByRole("navigation")).toBeVisible();
  return page;
}
