import { defineConfig, mergeConfig } from "vitest/config";
import viteConfig from "./vite.config.ts";

export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["src/test/setup.ts"],
      // e2e/** is Playwright, not Vitest.
      include: ["src/**/*.test.{ts,tsx}"],
      coverage: {
        provider: "v8",
        include: ["src/**"],
        exclude: [
          "src/main.tsx",
          "src/**/*.test.*",
          "src/test/**",
          "src/api/__fixtures__/**",
          "src/**/*.d.ts",
          "src/vite-env.d.ts",
        ],
        thresholds: { lines: 100, branches: 100, functions: 100, statements: 100 },
      },
    },
  }),
);
