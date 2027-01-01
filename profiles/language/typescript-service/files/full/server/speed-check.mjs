// Is the server fast (PE-1)? Starts it, calls each address in speed.json for a few seconds
// from several visitors at once, and fails when more than 1 in 40 answers takes longer than
// its limit, or when an answer is an error. autocannon only measures; the limits are ours.
// Add a line to speed.json for each address your visitors wait for.
import { spawn } from "node:child_process";
import { once } from "node:events";
import { readFile } from "node:fs/promises";
import { createInterface } from "node:readline";

import autocannon from "autocannon";

const { seconds, connections, addresses } = JSON.parse(
  await readFile("speed.json", "utf8"),
);
const server = spawn(process.execPath, ["src/main.ts"], {
  env: { ...process.env, PORT: "0" },
  stdio: ["ignore", "pipe", "inherit"],
});
const stopped = once(server, "exit").then(() => ["the server stopped"]);
const [line] = await Promise.race([
  once(createInterface({ input: server.stdout }), "line"),
  stopped,
]);
const base = /http:\/\/\S+/.exec(line)?.[0];
if (!base) throw new Error(`PE-1: the server did not start: ${line}`);

try {
  for (const { path, slowestMs } of addresses) {
    const result = await autocannon({
      url: base + path,
      connections,
      duration: seconds,
    });
    const slowest = result.latency.p97_5;
    const wrong = result.errors + result.timeouts + result.non2xx;
    const passed = wrong === 0 && result["2xx"] > 0 && slowest <= slowestMs;
    console.log(
      `PE-1: ${path} answers within ${slowest} ms (limit ${slowestMs} ms), ${wrong} errors: ${passed ? "pass" : "FAIL"}`,
    );
    if (!passed) process.exitCode = 1;
  }
} finally {
  server.kill();
}
