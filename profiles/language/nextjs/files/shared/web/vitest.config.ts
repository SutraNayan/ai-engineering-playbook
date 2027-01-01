// Tests and coverage (RE-2). The coverage floor is in scripts/check's command.
// Pages (src/app) are left to the end-to-end tests: the Next.js guide says Vitest can't
// test the ones that load data on the server.
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.{ts,tsx}"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/app/**"],
      reporter: ["text"],
    },
  },
});
