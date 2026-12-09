import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  use: { baseURL: "http://127.0.0.1:8765" },
  webServer: [{
    command: "npm run preview",
    url: "http://127.0.0.1:8765",
    reuseExistingServer: false,
  }, {
    command: "../../../.venv/bin/python -m uvicorn server:local_app --app-dir tests --host 127.0.0.1 --port 8767 --no-access-log",
    url: "http://127.0.0.1:8767",
    reuseExistingServer: false,
  }],
});
