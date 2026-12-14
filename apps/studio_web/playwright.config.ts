import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  retries: 0,
  reporter: "line",
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: "python -m uvicorn cadia_api.main:app --host 127.0.0.1 --port 8000",
      url: "http://127.0.0.1:8000/health",
      cwd: "../..",
      env: { CADIA_PROVIDER: "deterministic" },
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: "npm run dev -- --host 127.0.0.1",
      url: "http://127.0.0.1:5173",
      cwd: ".",
      reuseExistingServer: false,
      timeout: 30_000,
    },
  ],
});
