// The first journey: the home screen. Tests tagged @a11y are the accessibility
// run (AC-1); the others are the end-to-end tests (RE-4).
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("the home screen opens", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});

test(
  "the home screen has no problems axe can find",
  { tag: "@a11y" },
  async ({ page }) => {
    await page.goto("/");
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(results.violations).toEqual([]);
  },
);

test(
  "the keyboard reaches the main content",
  { tag: "@a11y" },
  async ({ page }) => {
    await page.goto("/");
    await page.keyboard.press("Tab");
    await expect(
      page.getByRole("link", { name: "Skip to the main content" }),
    ).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("main")).toBeFocused();
  },
);
