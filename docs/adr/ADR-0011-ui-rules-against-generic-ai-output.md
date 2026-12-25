# ADR-0011: UI rules against generic AI output

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner

## Context
Generic AI interfaces come from defaults: the same font, purple gradients, everything centred, cards for everything, emoji as icons, placeholder text.

## Options considered
The spec records no lost options: reason not recorded.

## Decision
Step 4 adds five defences:
1. **Inputs before pixels.** The owner gives sites and apps they like and dislike (and why), the brand (colours, fonts, tone), and real content and data (with private details removed). Placeholder text is not allowed in a prototype.
2. **The owner picks the direction** from two or three real options.
3. **A design-system file** holds the project's colours, fonts, spacing and component styles. Screens may only use values from it; a lint check rejects anything else.
4. **Design skills and connectors are allowed for UI work:** frontend design, design critique, accessibility review, UX writing and chart skills, current web-platform guidance, and Figma when the owner connects it.
5. **Review with eyes.** Every round produces desktop and phone screenshots. A separate reviewer critiques them against an anti-slop checklist kept in the design template, and the owner compares them with the approved prototype.

## Why
The spec names defaults as the cause of generic output. Reason for choosing these five defences: reason not recorded.

## Consequences
- Each project with screens has a `docs/design/design-system` file and a lint check against it.
- The design template carries the anti-slop checklist.

## Revisit if
Reason not recorded.
