import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";

// Los specs leen process.env.SEED_DEV_PASSWORD: se carga ../.env si existe (Node 24: process.loadEnvFile).
const envFile = new URL("../.env", import.meta.url);
if (existsSync(envFile)) {
  process.loadEnvFile(envFile);
}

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
      ENVIRONMENT: "local",
      COOKIE_SECURE: "false",
      WHATSAPP_PROVIDER: "fake",
      AI_PROVIDER: "fake",
      WIALON_MODE: "fake",
      PUBSUB_MODE: "fake",
      SEED_DEV_PASSWORD: process.env.SEED_DEV_PASSWORD ?? "",
    },
  },
});
