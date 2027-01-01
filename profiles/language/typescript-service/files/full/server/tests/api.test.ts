// The server's addresses, called the way a visitor's browser or an app calls them.
import type { AddressInfo } from "node:net";

import { afterAll, beforeAll, expect, test } from "vitest";

import { createApi } from "../src/api/index.ts";

const server = createApi();
let address = "";

beforeAll(async () => {
  await new Promise<void>((ready) => server.listen(0, "127.0.0.1", ready));
  address = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});

afterAll(() => server.close());

test("the health address says the server works", async () => {
  const answer = await fetch(`${address}/health`);
  expect(answer.status).toBe(200);
  expect(await answer.json()).toEqual({ ok: true });
});

test("an unknown address is answered with 404", async () => {
  expect((await fetch(`${address}/nothing-here`)).status).toBe(404);
});
