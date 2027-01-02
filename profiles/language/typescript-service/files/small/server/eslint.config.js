// ESLint settings, written by `playbook init` from the typescript-service profile.
// scripts/check runs ESLint as part of the style check (CQ-1), with the
// recommended rules of ESLint and typescript-eslint.
import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig([
  {
    files: ["**/*.{js,ts}"],
    extends: [js.configs.recommended, tseslint.configs.recommended],
  },
]);
