// The settings adapter reads the environment it is given (SE-7).
import { expect, test } from "vitest";
import { loadSettings } from "../src/adapters/settings";

test("loadSettings reads the given environment", () => {
  expect(loadSettings({})).toEqual({});
});

test("loadSettings reads the environment by default", () => {
  expect(loadSettings()).toEqual({});
});
