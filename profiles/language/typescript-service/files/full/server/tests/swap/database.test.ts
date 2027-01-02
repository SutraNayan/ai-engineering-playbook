// Swap tests: the same tests for every database adapter (RE-6). Add the real one here once it
// exists, to run only in the contract-live mode (see src/adapters/README.md).
import { afterAll, beforeAll, describe, expect, test } from "vitest";

import { openFakeDatabase } from "../../src/adapters/database/fake.ts";
import type { Database } from "../../src/core/ports/index.ts";

function swapTests(open: () => Promise<Database>): void {
  let database: Database;
  beforeAll(async () => {
    database = await open();
  });
  afterAll(() => database.close());

  test("a value comes back as it was given, whatever it holds", async () => {
    const text = "Robert'); drop table leads; --";
    const rows = await database.query("select $1::text as name", [text]);
    expect(rows).toEqual([{ name: text }]);
  });

  test("a wrong question is refused", async () => {
    await expect(
      database.query("select from nowhere at all"),
    ).rejects.toThrow();
  });
}

describe("the stand-in database, with every change in migrations/ made", () => {
  swapTests(openFakeDatabase);
});
