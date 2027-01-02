// Settings: the one place the server reads environment variables (SE-7).
//
// loadSettings reads them once, at start-up, checks them and hands back plain values in a
// Settings object. Every other part takes the values it needs from that object and never
// reads the environment itself; .semgrep/settings.yml fails the check when it does. Name each
// setting in the setup guide's list of keys.
//
// To add a setting, give Settings a field and read it in loadSettings. Stop at start-up when
// one that is needed is missing, and say its name, never its value.

/** What the environment looks like: names with a text, or nothing. */
export type Environment = Readonly<Record<string, string | undefined>>;

/** The server's settings. */
export interface Settings {
  /** The port the server listens on. */
  readonly port: number;
}

/** Read the settings from `env`, or from the real environment when none is given. */
export function loadSettings(env: Environment = process.env): Settings {
  const port = Number(env.PORT ?? "3000");
  if (!Number.isInteger(port) || port < 0 || port > 65535) {
    throw new Error("PORT is not a port number; use one from 0 to 65535");
  }
  return { port };
}
