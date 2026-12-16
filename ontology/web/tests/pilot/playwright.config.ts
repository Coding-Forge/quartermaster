import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  testMatch: "workspace.spec.ts",
  workers: 1,
  fullyParallel: false,
  timeout: 30_000,
  use: {
    baseURL: "http://127.0.0.1:18773",
    browserName: "chromium",
    serviceWorkers: "block",
    viewport: { width: 1440, height: 1100 },
  },
  webServer: {
    command: "node tests/pilot/server.mjs",
    cwd: new URL("../..", import.meta.url).pathname,
    url: "http://127.0.0.1:18773/",
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
