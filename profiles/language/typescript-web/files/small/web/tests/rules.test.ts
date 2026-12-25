// The first test: the rules module loads.
import { expect, test } from "vitest";

test("the rules module loads", async () => {
  const rules = await import("../src/rules");
  expect(rules).toBeTypeOf("object");
});
