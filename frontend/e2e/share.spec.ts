import { expect, test } from "@playwright/test";

import ar from "../src/i18n/ar.json" with { type: "json" };
import en from "../src/i18n/en.json" with { type: "json" };
import { signIn } from "./people";

test("sharing the health card by code, until the patient cancels it", async ({
  browser,
}) => {
  const patient = await signIn(browser, "patient");
  let link = "";

  await test.step("the patient makes a code", async () => {
    await patient.getByRole("link", { name: ar.nav.profile }).click();
    await patient.getByLabel(ar.profile.fields.allergies).fill("بنسلين");
    await patient.getByRole("button", { name: ar.profile.save }).click();
    await expect(patient.getByText(ar.profile.saved)).toBeVisible();
    await patient.goto("/card");
    await patient.getByRole("link", { name: ar.share.title }).click();
    const answer = patient.waitForResponse(
      (response) =>
        response.url().endsWith("/card-shares") &&
        response.request().method() === "POST",
    );
    await patient.getByRole("button", { name: ar.share.make }).click();
    const { token } = await (await answer).json();
    link = `/c#${token}`;
    await expect(
      patient.getByRole("img", { name: ar.share.codeLabel }),
    ).toBeVisible();
  });

  // No account, no cookies, and the page starts in English.
  const stranger = await (await browser.newContext()).newPage();
  const addresses: string[] = [];
  stranger.on("request", (request) => addresses.push(request.url()));

  await test.step("a stranger opens it and sees only the card", async () => {
    await stranger.goto(link);
    const card = stranger.getByRole("article");
    await expect(card.getByText("بنسلين")).toBeVisible();
    await expect(card.getByText(en.profile.fields.allergies)).toBeVisible();
    await expect(stranger.getByRole("navigation")).toHaveCount(0);
    // The code itself is in no address that a server could log.
    const code = link.slice("/c#".length);
    expect(addresses.some((address) => address.includes("card-shares"))).toBe(
      true,
    );
    expect(addresses.filter((address) => address.includes(code))).toEqual([]);
  });

  await test.step("after cancelling, it opens nothing", async () => {
    await patient.getByRole("button", { name: ar.share.cancel }).click();
    await patient.getByRole("button", { name: ar.share.confirm }).click();
    await expect(patient.getByText(ar.share.none)).toBeVisible();
    await stranger.reload();
    await expect(stranger.getByText(en.shared.ended)).toBeVisible();
    await expect(stranger.getByText("بنسلين")).toHaveCount(0);
  });

  await test.step("the patient's log shows both tries", async () => {
    await patient.getByRole("link", { name: ar.share.log }).click();
    await expect(patient.getByText(ar.access.codeHolder)).toHaveCount(2);
    await expect(patient.getByText(ar.access.codeEnded)).toHaveCount(1);
  });
});
