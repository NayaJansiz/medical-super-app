import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";

// Alphabets the app has no text in, so nobody downloads them ahead of time.
const UNUSED_FONT = /-(cyrillic|cyrillic-ext|vietnamese|extra|latin-ext)-/;

/** Writes /sw.js with the list of files this build made. */
function serviceWorker(): Plugin {
  const source = fileURLToPath(new URL("service-worker.js", import.meta.url));
  return {
    name: "service-worker",
    apply: "build",
    writeBundle({ dir }) {
      const files = [
        "/",
        ...readdirSync(`${dir}/assets`)
          .filter((name) => !UNUSED_FONT.test(name))
          .sort()
          .map((name) => `/assets/${name}`),
      ];
      const worker = readFileSync(source, "utf8");
      const version = createHash("sha256")
        .update(readFileSync(`${dir}/index.html`))
        .update(files.join())
        .update(worker)
        .digest("hex")
        .slice(0, 12);
      writeFileSync(
        `${dir}/sw.js`,
        worker
          .replace("__FILES__", JSON.stringify(files))
          .replace("__VERSION__", version),
      );
    },
  };
}

export default defineConfig({
  plugins: [react(), serviceWorker()],
  test: {
    environment: "jsdom",
    // e2e/ belongs to Playwright.
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["./src/test/setup.ts"],
    restoreMocks: true,
  },
  server: {
    allowedHosts: [".replit.dev", ".app.github.dev"],
    proxy: {
      "/health": "http://127.0.0.1:8000",
      "/api": "http://127.0.0.1:8000",
    },
  },
});
