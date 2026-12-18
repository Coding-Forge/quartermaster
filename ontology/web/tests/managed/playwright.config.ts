import { defineConfig } from "@playwright/test";

// Separate owned-server run, never concurrent with the legacy ontology suite.
// The executor supplies the reviewed build ID and backend wire fingerprint.
export default defineConfig({
  testDir: ".",
  testMatch: "workspace.spec.ts",
  workers: 1,
  fullyParallel: false,
  timeout: 30_000,
  use: {
    baseURL: "https://127.0.0.1:8772",
    browserName: "chromium",
    serviceWorkers: "block",
    ignoreHTTPSErrors: true,
    viewport: { width: 1440, height: 1100 },
  },
  webServer: {
    command: "node tests/managed/server.mjs",
    cwd: new URL("../..", import.meta.url).pathname,
    url: "https://127.0.0.1:8772/",
    ignoreHTTPSErrors: true,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
