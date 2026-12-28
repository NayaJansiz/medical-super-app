import { expect, test } from "@playwright/test";

import ar from "../src/i18n/ar.json" with { type: "json" };
import { signIn } from "./people";

test("the card opens without internet, until the patient logs out", async ({
  browser,
}) => {
  const patient = await signIn(browser, "patient");
  const context = patient.context();

  await test.step("used once with internet", async () => {
    await patient.getByRole("link", { name: ar.nav.profile }).click();
    await patient.getByLabel(ar.profile.fields.allergies).fill("لاتكس");
    await patient.getByRole("button", { name: ar.profile.save }).click();
    await expect(patient.getByText(ar.profile.saved)).toBeVisible();
    await patient.goto("/card");
    await expect(patient.getByText(ar.offline.kept)).toBeVisible();
    // The app's own files are saved in the background.
    await patient.evaluate(() => navigator.serviceWorker.ready);
  });

  await test.step("only the app's own files are stored, no answers", async () => {
    const stored = await patient.evaluate(async () => {
      const paths: string[] = [];
      for (const name of await caches.keys()) {
        const requests = await (await caches.open(name)).keys();
        paths.push(...requests.map((request) => new URL(request.url).pathname));
      }
      return paths;
    });
    expect(stored).toContain("/");
    expect(
      stored.filter((path) => path !== "/" && !path.startsWith("/assets/")),
    ).toEqual([]);
  });

  await test.step("a fresh start without internet shows the copy", async () => {
    await context.setOffline(true);
    await patient.goto("/");
    await expect(patient.getByRole("article").getByText("لاتكس")).toBeVisible();
  });

  await test.step("after logging out nothing is left", async () => {
    await context.setOffline(false);
    await patient.goto("/");
    await patient.getByRole("button", { name: ar.nav.logout }).click();
    await expect(patient.getByLabel(ar.fields.password)).toBeVisible();
    await context.setOffline(true);
    await patient.goto("/");
    await expect(patient.getByText(ar.errors.NETWORK)).toBeVisible();
    await expect(patient.getByText("لاتكس")).toHaveCount(0);
  });
});
