import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  testMatch: "**/*.spec.ts",
  workers: 1,
  timeout: 200000,
  use: {
    baseURL: "http://127.0.0.1:8874",
    channel: "chrome",
    viewport: { width: 1440, height: 940 },
  },
  webServer: {
    command:
      "KEWAT_BACKUPS=.run/browser-backups-$$ KEWAT_DATA=.run/browser-test-$$ /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)(allow network-outbound (remote ip \"localhost:*\"))' .venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 8874 --no-access-log",
    url: "http://127.0.0.1:8874/api/v1/session",
    reuseExistingServer: false,
  },
});
