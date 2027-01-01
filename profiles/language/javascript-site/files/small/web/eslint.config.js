// ESLint settings, written by `playbook init` from the javascript-site profile.
// scripts/check runs ESLint as part of the style check (CQ-1), with the
// recommended rules of ESLint and typescript-eslint.
import js from "@eslint/js";
import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig([
  globalIgnores(["coverage/"]),
  {
    files: ["**/*.js"],
    extends: [js.configs.recommended, tseslint.configs.recommended],
    rules: {
      // TypeScript's check (CQ-3) finds a name that does not exist, and knows the browser's.
      "no-undef": "off",
    },
  },
]);
