import { defineConfig } from "@playwright/test";

// El servidor E2E es platform-api sirviendo frontend/dist con fakes (sin credenciales reales).
export default defineConfig({
  testDir: "./tests/e2e",
  testIgnore: ["**/node_modules/**", "../blueprints/**"],
  timeout: 30000,
  retries: 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:8765",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "uv run lockus serve --service platform-api --port 8765",
    cwd: "..",
    url: "http://127.0.0.1:8765/healthz",
    reuseExistingServer: true,
    timeout: 60000,
    env: {
      ENVIRONMENT: "test",
      COOKIE_SECURE: "false",
      WHATSAPP_PROVIDER: "fake",
      AI_PROVIDER: "fake",
      WIALON_MODE: "fake",
      PUBSUB_MODE: "fake",
    },
  },
});
