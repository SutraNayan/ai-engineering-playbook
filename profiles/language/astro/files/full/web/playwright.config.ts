// End-to-end tests (RE-4) and the accessibility run (AC-1), written by
// `playbook init` from the astro profile. Every test runs at two sizes:
// a desktop screen (1280 by 800) and a phone (390 by 844).
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  forbidOnly: true,
  reporter: "list",
  use: { baseURL: "http://localhost:4173" },
  // Builds the screens and serves the built files, as a visitor would get them.
  // Astro moves its server to the background when an AI tool runs it; --ignore-lock keeps it
  // here, so Playwright can wait for it and stop it.
  webServer: {
    command:
      "node_modules/.bin/astro build && node_modules/.bin/astro preview --ignore-lock --port 4173",
    url: "http://localhost:4173",
    reuseExistingServer: false,
  },
  projects: [
    {
      name: "desktop",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1280, height: 800 },
      },
    },
    {
      name: "phone",
      use: {
        browserName: "chromium",
        viewport: { width: 390, height: 844 },
        deviceScaleFactor: 3,
        isMobile: true,
        hasTouch: true,
      },
    },
  ],
});
