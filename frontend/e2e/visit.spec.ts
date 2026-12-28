import { expect, test } from "@playwright/test";

import ar from "../src/i18n/ar.json" with { type: "json" };
import en from "../src/i18n/en.json" with { type: "json" };
import { signIn } from "./people";

test("a visit in Arabic, from booking to payment", async ({ browser }) => {
  const patient = await signIn(browser, "patient");
  const doctor = await signIn(browser, "doctor");
  // The seeded names are in English on purpose: mixed text must work too.
  const DOCTOR = "Demo Doctor";
  const PATIENT = "Demo Patient";

  await test.step("the patient asks for a time", async () => {
    await patient.getByRole("link", { name: ar.visits.book }).click();
    await patient
      .getByRole("button", {
        name: ar.book.seeTimesOf.replace("{{name}}", DOCTOR),
      })
      .click();
    await patient.getByRole("radio").first().check();
    await patient.getByRole("button", { name: /^اطلب موعد/ }).click();
    await expect(patient).toHaveURL("/visits");
    await expect(patient.getByText(ar.visits.status.requested)).toBeVisible();
    // Not before the doctor agrees.
    await expect(
      patient.getByRole("link", { name: ar.visits.join }),
    ).toHaveCount(0);
  });

  await test.step("the doctor confirms it", async () => {
    await doctor.reload();
    await doctor.getByRole("link", { name: ar.home.answer }).click();
    await expect(doctor.getByText(PATIENT)).toBeVisible();
    await doctor
      .getByRole("button", { name: ar.visits.confirm, exact: true })
      .click();
    await expect(
      doctor.getByRole("link", { name: ar.visits.join }),
    ).toBeVisible();
  });

  await test.step("both get the same video link", async () => {
    await patient.reload();
    const link = (page: typeof patient) =>
      page.getByRole("link", { name: ar.visits.join }).getAttribute("href");
    const url = await link(patient);
    expect(url).toMatch(/^https:\/\/.+\/msa-.{16,}$/);
    expect(await link(doctor)).toBe(url);
  });

  await test.step("the doctor completes it once it has started", async () => {
    await expect(
      doctor.getByRole("button", { name: ar.visits.complete }),
    ).toHaveCount(0);
    const { starts_at } = (
      await (await doctor.request.get("/api/v1/appointments")).json()
    )[0];
    // Move only the doctor's screen clock to one minute into the visit.
    await doctor.clock.setFixedTime(new Date(+new Date(starts_at) + 60_000));
    await doctor.reload();
    await doctor.getByRole("button", { name: ar.visits.complete }).click();
    await doctor
      .getByRole("button", { name: ar.visits.completeConfirm })
      .click();
    await doctor
      .getByRole("main")
      .getByRole("link", { name: ar.invoices.write })
      .click();
  });

  await test.step("the doctor writes the invoice with Arabic digits", async () => {
    await doctor.getByRole("button", { name: ar.invoices.write }).click();
    await doctor.getByLabel(ar.invoices.amount, { exact: true }).fill("٧٥٠٠٠");
    await doctor.getByRole("button", { name: /^ابعت فاتورة بـ/ }).click();
    await expect(
      doctor.getByRole("heading", { name: ar.invoices.unpaid }),
    ).toBeVisible();
  });

  await test.step("the patient sees it, unpaid", async () => {
    await patient.getByRole("link", { name: ar.invoices.title }).click();
    await expect(
      patient.getByRole("heading", { name: ar.invoices.unpaid }),
    ).toBeVisible();
    await expect(patient.getByText(/٧٥٬٠٠٠/)).toBeVisible();
  });

  await test.step("the doctor records the cash, and the patient sees it", async () => {
    await doctor.getByRole("button", { name: ar.invoices.pay }).click();
    await doctor.getByRole("button", { name: ar.invoices.payConfirm }).click();
    await expect(doctor.getByText(/^نقداً/)).toBeVisible();
    await patient.reload();
    await expect(
      patient.getByRole("heading", { name: ar.invoices.paid, exact: true }),
    ).toBeVisible();
  });

  await test.step("the health card shows it in both languages", async () => {
    await patient.getByRole("link", { name: ar.nav.profile }).click();
    await patient.getByLabel(ar.profile.fields.allergies).fill("بنسلين");
    await patient.getByRole("button", { name: ar.profile.save }).click();
    await expect(patient.getByText(ar.profile.saved)).toBeVisible();
    await patient.getByRole("link", { name: ar.nav.home }).click();
    await patient.getByRole("link", { name: ar.card.open }).click();
    const card = patient.getByRole("article");
    await expect(card.getByText("بنسلين")).toBeVisible();
    await expect(card.getByText(en.profile.fields.allergies)).toBeVisible();
    await expect(card.getByText(DOCTOR)).toBeVisible();
  });

  await test.step("the patient's log shows what the doctor did", async () => {
    await patient.getByRole("link", { name: ar.nav.access }).click();
    for (const action of [
      ar.access.actions.appointment_confirm,
      ar.access.actions.appointment_complete,
      ar.access.actions.invoice_create,
      ar.access.actions.invoice_pay,
    ]) {
      await expect(patient.getByText(action, { exact: true })).toBeVisible();
    }
  });
});
