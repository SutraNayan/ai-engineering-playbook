// Tests and coverage (RE-2). The coverage floor is in scripts/check's command.
// main.ts only starts the server: the speed check (PE-1) runs it.
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["tests/**/*.test.ts"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.ts"],
      exclude: ["src/main.ts"],
      reporter: ["text"],
    },
  },
});
