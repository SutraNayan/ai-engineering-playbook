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

// A visitor's text that runs as code in someone else's browser (SE-2). A fixed text is fine.
const textAsPageCode = [
  "AssignmentExpression[left.property.name=/^(innerHTML|outerHTML|srcdoc)$/]:not([right.type='Literal'])",
  "CallExpression[callee.property.name=/^(insertAdjacentHTML|createContextualFragment)$/]",
  "CallExpression[callee.object.name='document'][callee.property.name=/^write(ln)?$/]",
].map((selector) => ({
  selector,
  message: "SE-2: a text goes into the page as code; use textContent instead",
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
    // The <script> parts of .astro files, which run in the visitor's browser.
    files: ["**/*.astro/*.{js,ts}"],
    rules: {
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "no-restricted-syntax": ["error", ...settingsReads, ...textAsPageCode],
    },
  },
  {
    files: ["**/*.astro"],
    rules: {
      // A visitor's text shown as page code can run in someone else's browser.
      "astro/no-set-html-directive": "error",
      "no-eval": "error",
      "no-restricted-syntax": [
        "error",
        ...settingsReads,
        ...textAsPageCode,
      ],
    },
  },
]);
