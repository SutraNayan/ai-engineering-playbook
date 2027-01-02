// ESLint settings, written by `playbook init` from the nextjs profile.
// scripts/check runs ESLint as part of the style check (CQ-1), with the recommended rules of
// ESLint and typescript-eslint, and Next.js's own.
import js from "@eslint/js";
import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";
import tseslint from "typescript-eslint";

export default defineConfig([
  // What Next.js writes itself.
  globalIgnores([".next/", "next-env.d.ts"]),
  // Next.js's own rules: what makes its pages slow, React's rules, and common problems for
  // people with disabilities.
  ...nextVitals,
  ...nextTypescript,
  {
    files: ["**/*.{js,ts,tsx}"],
    extends: [js.configs.recommended, tseslint.configs.recommended],
  },
]);
