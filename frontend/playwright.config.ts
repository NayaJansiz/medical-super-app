import { defineConfig, devices } from "@playwright/test";

import { PASSWORD } from "./e2e/people";

const PORT = "8009";

// Browser tests of the built app against a real, freshly seeded database.
// Run them with `make e2e`.
export default defineConfig({
  testDir: "./e2e",
  forbidOnly: Boolean(process.env.CI),
  // One database for all tests, so one at a time.
  workers: 1,
  timeout: 60_000,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://localhost:${PORT}`,
    // Syria's time zone: the server works in UTC, so a mix-up shows.
    timezoneId: "Asia/Damascus",
    // Fail at the step that is stuck, not at the end of the test.
    actionTimeout: 10_000,
    trace: "retain-on-failure",
  },
  projects: [
    // A phone, because that is what most people will use.
    { name: "phone", use: { ...devices["Pixel 7"] } },
  ],
  webServer: {
    command: "../scripts/e2e_server.sh",
    url: `http://localhost:${PORT}/ready`,
    env: { E2E_PORT: PORT, E2E_PASSWORD: PASSWORD },
    timeout: 120_000,
    // An app that is already running may have used data.
    reuseExistingServer: false,
    stdout: "pipe",
  },
});
