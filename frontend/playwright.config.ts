import { defineConfig, devices } from "@playwright/test";

// Not the ports of `make dev`, so both can run at the same time.
const API_URL = "http://127.0.0.1:8100";
const WEB_URL = "http://localhost:3101";

const gracefulShutdown = { signal: "SIGTERM" as const, timeout: 5000 };

export default defineConfig({
  testDir: "tests/e2e",
  forbidOnly: Boolean(process.env.CI),
  // One at a time: every test uses the same API and database.
  workers: 1,
  reporter: "list",
  use: { baseURL: WEB_URL },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // Both are started for the tests. A busy port is an error: a running server is never reused.
  // `port` and not `url`: it sees any program on the port, also one that does not answer HTTP.
  webServer: [
    {
      name: "api",
      // Empties the database job_helper_e2e and serves the API with it.
      command: "uv --directory ../backend run python tests/e2e_api.py",
      port: 8100,
      reuseExistingServer: false,
      gracefulShutdown,
    },
    {
      name: "web",
      // The production build. It writes to .next, and a running `next dev` to .next/dev.
      command: "pnpm run build && pnpm exec next start --port 3101 --hostname localhost",
      port: 3101,
      reuseExistingServer: false,
      gracefulShutdown,
      timeout: 180_000,
      env: {
        NEXT_PUBLIC_API_URL: API_URL,
        NEXT_TELEMETRY_DISABLED: "1",
        NODE_OPTIONS: `${process.env.NODE_OPTIONS ?? ""} --dns-result-order=ipv4first`,
      },
    },
  ],
});
