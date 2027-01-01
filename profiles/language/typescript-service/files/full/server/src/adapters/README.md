# adapters: the database, outside services and npm packages, each in its own folder behind an interface in src/core/ports.

Only its own folder imports an outside package (CQ-9, `depcruise-outside-packages.json`).
`fetch` needs no import, but what it reaches is still an outside service: use it only in an
adapter here. No machine sees that; reviewers do.

Every adapter folder needs a stand-in, `fake.ts`, and swap tests, `tests/swap/<name>.test.ts`,
that run the same tests against both (RE-6: the check fails when either is missing).
`settings/` is exempt: it is the one place that reads environment variables (SE-7).

## The database

`database/fake.ts` is there from the start: a real Postgres that lives in memory, for the
tests. It makes every change in `migrations/` first, so the tests prove those work too.

To connect the real one:

1. Ask the owner to approve the package that talks to it. This example uses `pg` (since 2010,
   about 499 million downloads a month) with `@types/pg`. Add both, and their line in
   `docs/libraries.md`.

2. Add `DATABASE_URL` to `settings/index.ts`. It holds a password: it never goes in the code.

3. Write `database/live.ts`, the only file that imports the package:

   ```ts
   // The real database. Only this file knows the package that talks to it.
   import { Pool } from "pg";

   import type { Database } from "../../core/ports/index.ts";

   export function openDatabase(url: string): Database {
     const pool = new Pool({
       connectionString: url,
       statement_timeout: 10_000,
     });
     return {
       async query<Row>(sql: string, values: readonly unknown[] = []) {
         return (await pool.query(sql, [...values])).rows as Row[];
       },
       close: () => pool.end(),
     };
   }
   ```

4. In `tests/swap/database.test.ts`, import `openDatabase` and add the real one below the
   stand-in. Give it a database made for tests only, never the real one:

   ```ts
   // Vitest's --mode is in import.meta.env.MODE ("test" unless asked for).
   type Meta = { env?: Record<string, string | undefined> };
   const live = (import.meta as unknown as Meta).env?.MODE === "contract-live";

   describe.runIf(live)("the real database", () => {
     swapTests(async () => openDatabase(process.env.TEST_DATABASE_URL ?? ""));
   });
   ```

   Run it weekly or by hand, never on every change:
   `TEST_DATABASE_URL=... node_modules/.bin/vitest run --mode contract-live tests/swap`.

Tried on 2027-01-01 with pg 8.23.1: the same tests passed against the stand-in and a real
Postgres.

The stand-in takes one question at a time. What happens when two people change the same thing
at once can only be tested against a real Postgres.

The real adapter's lines count as untested on every other run (RE-2). Keep it as thin as the
example.
