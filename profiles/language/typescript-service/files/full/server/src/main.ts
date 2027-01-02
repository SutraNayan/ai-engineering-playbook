// Starts the server: `npm start`. It puts the parts together and holds no rules.
import type { AddressInfo } from "node:net";

import { loadSettings } from "./adapters/settings/index.ts";
import { createApi } from "./api/index.ts";

const server = createApi();
server.listen(loadSettings().port, () => {
  const { port } = server.address() as AddressInfo;
  console.log(`listening on http://localhost:${port}`);
});
