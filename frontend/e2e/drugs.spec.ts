import { expect, test } from "@playwright/test";

import ar from "../src/i18n/ar.json" with { type: "json" };
import { signIn } from "./people";

test("medicines in Arabic: find one, then check it with another", async ({
  browser,
}) => {
  const page = await signIn(browser, "patient");
  await page.getByRole("link", { name: ar.drugs.open }).click();
  await page.getByLabel(ar.drugs.search).fill("alph");
  await page.getByRole("link", { name: /Alphamed 100/ }).click();
  // The seeded dose is not verified, so it must not be here.
  await expect(page.getByText(ar.drugs.doseHidden)).toBeVisible();
  await expect(page.getByRole("link", { name: /Alphafast 100/ })).toBeVisible();

  await page.goBack();
  await expect(page.getByLabel(ar.drugs.search)).toHaveValue("alph");
  await page.getByRole("link", { name: /Alphamed 100/ }).click();

  await page.getByRole("link", { name: ar.drugs.checkThis }).click();
  await page.getByLabel(ar.drugs.search).fill("Betazol");
  await page
    .getByRole("button", {
      name: ar.check.addName.replace("{{name}}", "Betazol 50"),
    })
    .click();
  await page.getByRole("button", { name: ar.check.check, exact: true }).click();
  await expect(page.getByText(ar.check.severity.severe)).toBeVisible();
  await expect(page.getByText(ar.check.ask)).toBeVisible();
});
