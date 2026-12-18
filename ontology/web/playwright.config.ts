import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  testIgnore: ["**/pilot/**", "**/managed/**"],
  workers: 1,
  fullyParallel: false,
  use: { baseURL: "http://127.0.0.1:8772", viewport: { width: 1440, height: 1100 } },
  webServer: {
    command: "uv run --project .. --locked --extra api python ../local_api.py --allow-test-identities --allow-mock-planning --seed-fixture --web --port 8772 --catalog-id synthetic-maintenance --catalog-id synthetic-procurement --use-case-id supply-chain-impact --use-case-id procurement-planning",
    url: "http://127.0.0.1:8772/health",
    reuseExistingServer: false,
  },
});
