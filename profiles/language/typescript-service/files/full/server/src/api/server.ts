// The server's addresses. Keep each one thin: read the request, call an action, answer.
import { createServer, type Server, type ServerResponse } from "node:http";

function answer(response: ServerResponse, status: number, body: object): void {
  response.writeHead(status, { "content-type": "application/json" });
  response.end(JSON.stringify(body));
}

/** The server, not listening yet. */
export function createApi(): Server {
  return createServer((request, response) => {
    if (request.method === "GET" && request.url === "/health") {
      answer(response, 200, { ok: true });
    } else {
      answer(response, 404, { error: "There is nothing at this address." });
    }
  });
}
