import { expect, test } from "@playwright/test";

import ar from "../src/i18n/ar.json" with { type: "json" };
import { signIn } from "./people";

test("readings in Arabic: the patient writes one, the doctor sees it", async ({
  browser,
}) => {
  // The seeded patient already shares their record with the seeded doctor.
  const patient = await signIn(browser, "patient");
  await patient.getByRole("link", { name: ar.readings.open }).click();
  await patient.getByLabel(ar.readings.upper).fill("190");
  await patient.getByLabel(ar.readings.lower).fill("100");
  await patient.getByRole("button", { name: ar.readings.save }).click();
  await expect(
    patient.getByText(ar.readings.advice.pressure_very_high),
  ).toBeVisible();

  const doctor = await signIn(browser, "doctor");
  await expect(doctor.getByText(ar.home.attention_one)).toBeVisible();
  await doctor.getByRole("link", { name: ar.patients.open }).click();
  await expect(
    doctor.getByText(ar.readings.flags.pressure_very_high),
  ).toBeVisible();
  await doctor.getByRole("link", { name: "Demo Patient" }).first().click();
  await expect(
    doctor.getByRole("heading", { name: "Demo Patient" }),
  ).toBeVisible();
  await expect(doctor.getByText("١٩٠/١٠٠")).toBeVisible();

  await patient.getByRole("link", { name: ar.nav.access }).click();
  await expect(patient.getByText(ar.access.actions.reading_read)).toBeVisible();
});
