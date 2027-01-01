// Tests and coverage (RE-2). The coverage floor is in scripts/check's command.
// getViteConfig gives the tests the project's own Astro settings. Pages and .astro files are
// left to the end-to-end tests: Astro calls its way to test them alone experimental.
/// <reference types="vitest/config" />
import { getViteConfig } from "astro/config";

export default getViteConfig({
  test: {
    include: ["tests/**/*.test.ts"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.ts"],
      reporter: ["text"],
    },
  },
});
