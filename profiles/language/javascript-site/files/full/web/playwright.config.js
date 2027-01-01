// End-to-end tests (RE-4) and the accessibility run (AC-1), written by
// `playbook init` from the javascript-site profile. Every test runs at two sizes:
// a desktop screen (1280 by 800) and a phone (390 by 844).
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  forbidOnly: true,
  reporter: "list",
  use: { baseURL: "http://127.0.0.1:4173" },
  // Serves the site's folder as it is, with the small server that comes with Python.
  webServer: {
    command:
      "../scripts/py -m http.server 4173 --bind 127.0.0.1 --directory src",
    url: "http://127.0.0.1:4173",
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
