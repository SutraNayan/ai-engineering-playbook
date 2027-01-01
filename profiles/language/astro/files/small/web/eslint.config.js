// ESLint settings, written by `playbook init` from the astro profile.
// scripts/check runs ESLint as part of the style check (CQ-1), with the recommended rules of
// ESLint and typescript-eslint, and those for .astro files.
import js from "@eslint/js";
import astro from "eslint-plugin-astro";
import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

// Settings are read in one place, src/settings.ts (SE-7). semgrep can't read .astro files.
const settingsReads = [
  "MemberExpression[object.type='MetaProperty'][property.name='env']",
  "MemberExpression[object.name='process'][property.name='env']",
].map((selector) => ({
  selector,
  message:
    "SE-7: read it in src/settings.ts (loadSettings) and pass the value in",
}));

export default defineConfig([
  // What Astro writes itself.
  globalIgnores(["dist/", ".astro/", "coverage/"]),
  // Rules for .astro files: common mistakes, and problems for people with disabilities.
  ...astro.configs.recommended,
  ...astro.configs["jsx-a11y-recommended"],
  {
    files: ["**/*.{js,mjs,ts}"],
    extends: [js.configs.recommended, tseslint.configs.recommended],
  },
  {
    files: ["**/*.astro"],
    rules: {
      // A visitor's text shown as page code can run in someone else's browser.
      "astro/no-set-html-directive": "error",
      "no-restricted-syntax": ["error", ...settingsReads],
    },
  },
]);
