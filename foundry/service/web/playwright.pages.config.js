import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./showcase",
  workers: 1,
  use: { baseURL: "http://127.0.0.1:8768/quartermaster/" },
  webServer: [{
    command: "npm run preview",
    url: "http://127.0.0.1:8765",
    reuseExistingServer: false,
  }, {
    command: "../../../.venv/bin/python showcase/server.py",
    url: "http://127.0.0.1:8768/quartermaster/",
    reuseExistingServer: false,
  }],
});
