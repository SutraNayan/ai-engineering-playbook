# adapters: outside services and npm packages other than approved UI packages, each in its own folder behind an interface in src/core/ports.

Each outside service or npm package gets its own folder here, and only that folder
imports it. The boundary check (CQ-9, `depcruise-outside-packages.json`) fails on an npm
package imported anywhere in `src/` outside `src/adapters/`, unless the owner approved it: as a
core helper, or as a UI package for the pages. Astro's own are approved from the
start. ESLint checks the same in `.astro` files, which dependency-cruiser can't read.

Ways of reaching a service or storing data that need no import, such as `fetch`,
`localStorage` and `indexedDB`, are still outside services: use each only in an adapter
here. No machine sees that; reviewers do.

A database or a service with a secret key is reached only on the server. An adapter for one
is never used in a `<script>` of an `.astro` file: that part runs in the visitor's browser.

Every adapter folder needs a stand-in, `fake.ts`, and swap tests,
`tests/swap/<name>.test.ts`, that run the same tests against both (RE-6: the check fails
when either is missing). A loose file such as `adapters/maps.ts` fails too: put each
adapter in its own folder. Never start an adapter folder's name with `_`: the check skips
those folders, so an adapter named that way escapes it. `settings/` is exempt: it is the
one place that reads environment variables (SE-7).

## Worked example: a geocoder

1. The port, in `src/core/ports/index.ts`. The core owns it and uses only it:

   ```ts
   export interface Geocoder {
     /** The latitude and longitude of `address`, or undefined when it is not found. */
     locate(address: string): Promise<[number, number] | undefined>;
   }
   ```

2. The stand-in, `src/adapters/geocoder/fake.ts`: in memory, free and offline.

   ```ts
   import type { Geocoder } from "../../core/ports";

   export class FakeGeocoder implements Geocoder {
     constructor(private readonly known: Map<string, [number, number]>) {}

     async locate(address: string): Promise<[number, number] | undefined> {
       return this.known.get(address);
     }
   }
   ```

3. The real adapter, `src/adapters/geocoder/live.ts`, the only module that imports the
   outside package. It translates the package's answer into the port's shape:

   ```ts
   import { Client } from "some-maps-package"; // the outside package: imported here and nowhere else
   import type { Geocoder } from "../../core/ports";

   export class LiveGeocoder implements Geocoder {
     private readonly client: Client;

     constructor(serviceUrl: string) {
       this.client = new Client(serviceUrl);
     }

     async locate(address: string): Promise<[number, number] | undefined> {
       const found = await this.client.find(address);
       return found === null ? undefined : [found.lat, found.lng];
     }
   }
   ```

4. The swap tests, `tests/swap/geocoder.test.ts`: one set of tests for every geocoder. The
   stand-in runs on every check. The real one runs only in the `contract-live` mode, with
   `node_modules/.bin/vitest run --mode contract-live tests/swap`, weekly or by hand,
   never on every change. Its service address comes from the settings (`mapsUrl`, added
   as `src/adapters/settings/index.ts` shows):

   ```ts
   import { describe, expect, test } from "vitest";
   import { FakeGeocoder } from "../../src/adapters/geocoder/fake";
   import { LiveGeocoder } from "../../src/adapters/geocoder/live";
   import { loadSettings } from "../../src/adapters/settings";
   import type { Geocoder } from "../../src/core/ports";

   // Vitest's --mode is in import.meta.env.MODE ("test" unless asked for).
   type Meta = { env?: Record<string, string | undefined> };
   const live = (import.meta as unknown as Meta).env?.MODE === "contract-live";
   const DOWNING_STREET: [number, number] = [51.5034, -0.1276];

   function swapTests(make: () => Geocoder): void {
     test("a known address has its place", async () => {
       const place = await make().locate("10 Downing Street, London");
       expect(place?.map((n) => n.toFixed(2))).toEqual(["51.50", "-0.13"]);
     });

     test("an unknown address is not found", async () => {
       const place = await make().locate("no such street, nowhere");
       expect(place).toBeUndefined();
     });
   }

   describe("the stand-in geocoder", () => {
     const known = new Map([["10 Downing Street, London", DOWNING_STREET]]);
     swapTests(() => new FakeGeocoder(known));
   });

   describe.runIf(live)("the real geocoder", () => {
     swapTests(() => new LiveGeocoder(loadSettings().mapsUrl));
   });
   ```

Every other test uses the stand-in. Swapping the maps package later means writing a new
`live.ts` and changing one line of wiring; the swap tests say when it is done.

The real adapter counts toward the coverage floor (RE-2), but its swap tests run only in
the `contract-live` mode, so on every other run its lines count as untested. Cover its
translation without the network: a unit test, such as `tests/geocoder-live.test.ts`, puts
a small stub in place of the package's client (Vitest's `vi.mock("some-maps-package", ...)`)
and checks that `locate` turns the stub's answer into the port's shape, and a missing
place into `undefined`.
