import { defineConfig } from "@playwright/test";

const NO_WEBGL = /no WebGL/;

// The API serves the built app (web/dist) on loopback only, over a seeded synthetic DB.
export default defineConfig({
  testDir: "e2e",
  // One server, one DB: the review spec mutates it, so run serially.
  workers: 1,
  use: { baseURL: "http://127.0.0.1:8765" },
  webServer: {
    command: "uv run python e2e/seed.py",
    url: "http://127.0.0.1:8765/api/months",
    reuseExistingServer: false,
  },
  projects: [
    { name: "chromium", use: { browserName: "chromium" }, grepInvert: NO_WEBGL },
    {
      name: "no-webgl",
      use: { browserName: "chromium", launchOptions: { args: ["--disable-webgl", "--disable-3d-apis"] } },
      grep: NO_WEBGL,
    },
  ],
});
