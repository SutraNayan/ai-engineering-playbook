// The first test: the core loads.
import { expect, test } from "vitest";

test("the core loads", async () => {
  const core = await import("../src/core/index.ts");
  expect(core).toBeTypeOf("object");
});
