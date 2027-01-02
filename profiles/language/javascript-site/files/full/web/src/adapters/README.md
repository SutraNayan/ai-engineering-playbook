# adapters: outside services and outside code, each in its own folder.

Each outside service or piece of outside code gets its own folder here, and only that folder
uses it (CQ-9, `depcruise-outside-packages.json`). `fetch`, `localStorage` and `indexedDB`
need no import, but each is still an outside service: use it only in an adapter here. No
machine sees that; reviewers do.

Every adapter folder needs a stand-in, `fake.js`, and swap tests, `tests/swap/<name>.test.js`,
that run the same tests against both (RE-6: the check fails when either is missing).

**Nothing secret can be in this site.** Every visitor can read all of its files. A service
that needs a secret key needs a small server in between.

## Worked example: a geocoder

1. The stand-in, `src/adapters/geocoder/fake.js`: in memory, free and offline.

   ```js
   /** @param {Map<string, [number, number]>} known */
   export const fakeGeocoder = (known) => ({
     /** @param {string} address */
     locate: async (address) => known.get(address),
   });
   ```

2. The real one, `src/adapters/geocoder/live.js`. It turns the service's answer into the same
   shape:

   ```js
   /** @param {string} serviceUrl @returns {ReturnType<import("./fake.js").fakeGeocoder>} */
   export const liveGeocoder = (serviceUrl) => ({
     locate: async (address) => {
       const answer = await fetch(
         `${serviceUrl}?q=${encodeURIComponent(address)}`,
       );
       const found = await answer.json();
       return found ? [found.lat, found.lng] : undefined;
     },
   });
   ```

3. The swap tests, `tests/swap/geocoder.test.js`: one set of tests for both. The stand-in runs
   on every check. The real one runs only when you ask, with
   `node_modules/.bin/vitest run --mode contract-live tests/swap`.

   ```js
   import { describe, expect, test } from "vitest";
   import { fakeGeocoder } from "../../src/adapters/geocoder/fake.js";
   import { liveGeocoder } from "../../src/adapters/geocoder/live.js";

   // Vitest's --mode is in import.meta.env.MODE ("test" unless asked for).
   const live = /** @type {any} */ (import.meta).env?.MODE === "contract-live";

   /** @param {() => ReturnType<typeof fakeGeocoder>} make */
   function swapTests(make) {
     test("an unknown address is not found", async () => {
       expect(await make().locate("no such street, nowhere")).toBeUndefined();
     });
   }

   describe("the stand-in", () => swapTests(() => fakeGeocoder(new Map())));
   describe.runIf(live)("the real one", () =>
     swapTests(() => liveGeocoder("https://maps.example.com/find")),
   );
   ```
