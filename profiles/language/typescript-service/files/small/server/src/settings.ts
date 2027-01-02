// Settings: the one place the project reads environment variables (SE-7).
//
// loadSettings reads them once, at start-up, checks them and hands back plain values in a
// Settings object. Every other part takes the values it needs from that object and never
// reads the environment itself; .semgrep/settings.yml fails the check when it does. Name each
// setting in the setup guide's list of keys.
//
// To add a setting, give Settings a field and read it in loadSettings:
//
//   export interface Settings {
//     readonly mailKey: string;
//   }
//
//   export function loadSettings(env: Environment = process.env): Settings {
//     const mailKey = env.MAIL_KEY ?? "";
//     if (!mailKey) throw new Error("MAIL_KEY is not set; add it to the environment");
//     return { mailKey };
//   }

/** What the environment looks like: names with a text, or nothing. */
export type Environment = Readonly<Record<string, string | undefined>>;

/** The project's settings. No fields yet (see above). */
// eslint-disable-next-line @typescript-eslint/no-empty-object-type -- add the first setting as a field here
export interface Settings {}

/** Read the settings from `env`, or from the real environment when none is given. */
export function loadSettings(env: Environment = process.env): Settings {
  void env; // Nothing to read yet: read each new setting from `env` here.
  return {};
}
