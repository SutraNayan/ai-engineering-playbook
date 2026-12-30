// Settings: the one place the front end reads environment variables (SE-7).
//
// loadSettings reads them once, at start-up, checks them and hands back plain values in a
// Settings object. Every other part of the front end takes the values it needs from that
// object and never reads the environment itself; .semgrep/settings.yml fails the check when
// it does. Name each setting in the setup guide's list of keys.
//
// Everything the screens read here is sent to every visitor's browser, so a secret key
// never goes here: it stays on the server. Vite puts in import.meta.env only the variables
// whose names start with VITE_ (https://vite.dev/guide/env-and-mode; Vitest does the same
// for the tests, seen in a run with Vitest 5.1.2 on 2026-12-27).
//
// To add a setting, give Settings a field and read it in loadSettings:
//
//   export interface Settings {
//     readonly mapsUrl: string;
//   }
//
//   export function loadSettings(env = environment()): Settings {
//     const mapsUrl = env.VITE_MAPS_URL ?? "";
//     if (!mapsUrl) throw new Error("VITE_MAPS_URL is not set; add it to the environment");
//     return { mapsUrl };
//   }

/** The environment, as Vite gives it to the screens and Vitest to the tests, or nothing. */
function environment(): Record<string, string | undefined> {
  // import.meta.env has no type until Vite's own types are loaded, so it is read through
  // this type here. Keep it one expression: Vite swaps in the values only where the code
  // says import.meta.env itself, so a copy of import.meta in a variable would read nothing
  // in the built screens.
  return (
    (import.meta as unknown as { env?: Record<string, string | undefined> })
      .env ?? {}
  );
}

/** The front end's settings, read once at start-up. No fields yet (see above). */
// eslint-disable-next-line @typescript-eslint/no-empty-object-type -- add the first setting as a field here
export interface Settings {}

/** Read the settings from `env`, or from import.meta.env when none is given. */
export function loadSettings(
  env: Record<string, string | undefined> = environment(),
): Settings {
  void env; // Nothing to read yet: read each new setting from `env` here.
  return {};
}
