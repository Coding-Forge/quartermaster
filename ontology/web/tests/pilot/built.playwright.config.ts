import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  testMatch: "built.spec.ts",
  workers: 1,
  fullyParallel: false,
  timeout: 45_000,
  use: {
    baseURL: "https://127.0.0.1:18773",
    browserName: "chromium",
    // Trust only this test's ephemeral certificate, never change app trust.
    ignoreHTTPSErrors: true,
    serviceWorkers: "block",
    viewport: { width: 1440, height: 1100 },
  },
  webServer: {
    command: "node tests/pilot/built-server.mjs",
    cwd: new URL("../..", import.meta.url).pathname,
    url: "https://127.0.0.1:18773/",
    ignoreHTTPSErrors: true,
    reuseExistingServer: false,
  },
});
