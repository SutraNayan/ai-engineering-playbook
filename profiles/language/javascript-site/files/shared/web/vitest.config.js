// Tests and coverage (RE-2). The coverage floor is in scripts/check's command.
// The tests run in jsdom, a stand-in for the browser, so a test can look at what a feature
// puts on the page. main.js only starts the features: the end-to-end tests cover it.
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.js"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.js"],
      exclude: ["src/main.js"],
      reporter: ["text"],
    },
  },
});
