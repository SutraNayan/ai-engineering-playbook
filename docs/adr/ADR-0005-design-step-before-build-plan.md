# ADR-0005: A visible design step signed off before the build plan; tool-neutral prototype viewing

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner (the step and its sign-off); Claude's call (where prototypes live and how they are viewed)

## Context
The owner saw screens only after they were coded. The steps went from engineering rules straight to building. The portfolio added a design step afterwards, but its previews were local links that are now gone, and the fix never reached the reusable notes.

## Options considered
The spec records no lost options for the design step itself: reason not recorded.

For viewing prototypes the spec names several ways, each tied to a tool:
- In Claude, a private artifact page the owner opens in the Claude app.
- With other tools, a private preview behind Cloudflare Access (on Cloudflare's free plan for small teams).
- The file opened locally on the Mac.

## Decision
Step 4, UX and UI design, runs when step 1 lists an interface: journeys, then sketches, then visual direction, then a clickable prototype on fake data, desktop and phone, with pictures saved in `docs/design/`. The owner's sign-off on the prototype unlocks step 7, the build plan. It runs alongside steps 3, 5 and 6.

The prototype's files and screenshots always live in the repo (`docs/design/`), so any AI tool can make them and the record lasts. Viewing is swappable, like an adapter, as listed above.

## Why
Principle 2 is "see it before it's built": anything a person sees, hears or clicks is designed and signed off before the build plan. Keeping the files in the repo means any AI tool can make them and the record lasts. Viewing is a swappable adapter so no single tool is required.

## Consequences
- A slice is done only when the owner has seen it work and compared the screens with the prototype.
- Sharing outside Claude uses the private Cloudflare preview.

## Revisit if
Reason not recorded.
