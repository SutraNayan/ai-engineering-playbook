// The stand-in database: a real Postgres that lives in memory, for the tests only. Each one
// starts empty and runs every file in migrations/, so the tests also prove those work.
import { readdir, readFile } from "node:fs/promises";

import { PGlite } from "@electric-sql/pglite";

import type { Database } from "../../core/ports/index.ts";

const MIGRATIONS = new URL("../../../migrations/", import.meta.url);

/** A new, empty database with every change in migrations/ made, in order. */
export async function openFakeDatabase(): Promise<Database> {
  const postgres = new PGlite();
  const files = (await readdir(MIGRATIONS)).filter((name) =>
    name.endsWith(".sql"),
  );
  for (const name of files.sort()) {
    await postgres.exec(await readFile(new URL(name, MIGRATIONS), "utf8"));
  }
  return {
    async query<Row>(sql: string, values: readonly unknown[] = []) {
      return (await postgres.query<Row>(sql, [...values])).rows;
    },
    close: () => postgres.close(),
  };
}
