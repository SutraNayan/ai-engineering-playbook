// ESLint settings, written by `playbook init` from the typescript-web profile.
// scripts/check runs ESLint three ways: the style check (CQ-1) runs every rule
// except the two below, and CQ-2 and CQ-4 each run one of them on its own.
// The floors (complexity 10, the naming rule) come from the playbook. Change a
// floor only with a decision record.
import js from "@eslint/js";
import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig([
  // Built files (the web-app profile's `vite build` writes dist/).
  globalIgnores(["dist/"]),
  {
    files: ["**/*.{js,ts}"],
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
          format: ["camelCase", "UPPER_CASE"],
          leadingUnderscore: "allow",
          trailingUnderscore: "allow",
        },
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
