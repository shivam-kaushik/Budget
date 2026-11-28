import { defineConfig } from "@playwright/test";

// Specs arrive in Task 19; the API serves the built app on loopback only.
export default defineConfig({
  testDir: "e2e",
  use: { baseURL: "http://127.0.0.1:8765" },
});
