// The settings adapter reads the environment it is given, and refuses a wrong value (SE-7).
import { expect, test } from "vitest";

import { loadSettings } from "../src/adapters/settings/index.ts";

test("loadSettings reads the given environment", () => {
  expect(loadSettings({ PORT: "8080" })).toEqual({ port: 8080 });
  expect(loadSettings({})).toEqual({ port: 3000 });
});

test("loadSettings refuses a port that is not one", () => {
  expect(() => loadSettings({ PORT: "many" })).toThrow("PORT");
});
