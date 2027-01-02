// ESLint settings, written by `playbook init` from the astro profile.
// scripts/check runs ESLint three ways: the style check (CQ-1) runs every rule
// except the two below, and CQ-2 and CQ-4 each run one of them on its own.
// The floors (complexity 10, the naming rule) come from the playbook. Change a
// floor only with a decision record.
import js from "@eslint/js";
import { defineConfig, globalIgnores } from "eslint/config";
import astro from "eslint-plugin-astro";
import tseslint from "typescript-eslint";

// Settings are read in one place, src/adapters/settings (SE-7).
const settingsReads = [
  "MemberExpression[object.type='MetaProperty'][property.name='env']",
  "MemberExpression[object.name='process'][property.name='env']",
].map((selector) => ({
  selector,
  message:
    "SE-7: read it in src/adapters/settings (loadSettings) and pass the value in",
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

// Anything that is not a file of the project, nor Astro's own (CQ-9). The owner approves a
// package for the pages: add its name after astro.
const outsidePackage = {
  regex: "^(?!\\.{1,2}/|astro(:|/|$))",
  message: "CQ-9: use an outside package only in its adapter in src/adapters",
};

// A file inside another part, instead of its index.ts (CQ-8).
const insideAPart = {
  regex: "^\\.\\./.*(core|features)/[^/]+/(?!index(\\.ts)?$).+",
  message: "CQ-8: import it from that part's index.ts",
};
const insideANeighbour = {
  regex: "^\\.\\./[^./][^/]*/(?!index(\\.ts)?$).+",
  message: "CQ-8: import it from that part's index.ts",
};

export default defineConfig([
  // CQ-1 switches two rules off, so a comment that allows one of them would look unused.
  { linterOptions: { reportUnusedDisableDirectives: "off" } },
  // What Astro writes itself.
  globalIgnores(["dist/", ".astro/", "coverage/"]),
  // Rules for .astro files: common mistakes, and problems for people with disabilities.
  ...astro.configs.recommended,
  ...astro.configs["jsx-a11y-recommended"],
  {
    files: ["**/*.{js,mjs,ts}"],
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
    // semgrep and dependency-cruiser can't read .astro files, so what they check elsewhere
    // is checked here: SE-2, SE-7, CQ-8 and CQ-9.
    files: ["**/*.astro"],
    rules: {
      // A visitor's text shown as page code can run in someone else's browser (SE-2).
      "astro/no-set-html-directive": "error",
      "no-eval": "error",
      "no-restricted-syntax": ["error", ...settingsReads, ...textAsPageCode],
      "no-restricted-imports": [
        "error",
        { patterns: [outsidePackage, insideAPart] },
      ],
    },
  },
  {
    files: ["src/features/**/*.astro"],
    rules: {
      "no-restricted-imports": [
        "error",
        { patterns: [outsidePackage, insideAPart, insideANeighbour] },
      ],
    },
  },
]);
