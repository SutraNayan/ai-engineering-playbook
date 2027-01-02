// ESLint settings, written by `playbook init` from the nextjs profile.
// scripts/check runs ESLint three ways: the style check (CQ-1) runs every rule
// except the two below, and CQ-2 and CQ-4 each run one of them on its own.
// The floors (complexity 10, the naming rule) come from the playbook. Change a
// floor only with a decision record.
import js from "@eslint/js";
import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";
import tseslint from "typescript-eslint";

export default defineConfig([
  // CQ-1 switches two rules off, so a comment that allows one of them would look unused.
  { linterOptions: { reportUnusedDisableDirectives: "off" } },
  // What Next.js writes itself.
  globalIgnores([".next/", "next-env.d.ts"]),
  // Next.js's own rules: what makes its pages slow, React's rules, and common problems for
  // people with disabilities.
  ...nextVitals,
  ...nextTypescript,
  {
    files: ["**/*.{js,ts,tsx}"],
    extends: [js.configs.recommended, tseslint.configs.recommended],
    rules: {
      // Functions stay simple (CQ-4): at most 10 paths through each one.
      complexity: ["error", 10],
      // Names follow the TypeScript standard (CQ-2): the rule's default options,
      // plus quoted names (such as "Content-Type") left as they are.
      "@typescript-eslint/naming-convention": [
        "error",
        {
          selector: "default",
          format: ["camelCase"],
          leadingUnderscore: "allow",
          trailingUnderscore: "allow",
        },
        { selector: "import", format: ["camelCase", "PascalCase"] },
        {
          selector: "variable",
          format: ["camelCase", "PascalCase", "UPPER_CASE"],
          leadingUnderscore: "allow",
          trailingUnderscore: "allow",
        },
        // A function that is a part of a screen starts with a capital, as React needs.
        { selector: "function", format: ["camelCase", "PascalCase"] },
        { selector: "typeLike", format: ["PascalCase"] },
        {
          selector: [
            "classProperty",
            "objectLiteralProperty",
            "typeProperty",
            "classMethod",
            "objectLiteralMethod",
            "typeMethod",
            "accessor",
            "enumMember",
          ],
          format: null,
          modifiers: ["requiresQuotes"],
        },
      ],
    },
  },
]);
