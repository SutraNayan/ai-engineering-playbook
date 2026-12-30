# Principles

These are the rules that are always true, in every project, whatever the language or the tool. They change only by a deliberate decision record.

## The four levels

The playbook is built like the code it governs: a part that never changes, and parts that change with technology.

| Level | What it is | Changes when … | Lives in |
|---|---|---|---|
| 1. Principles | What's always true | Never, except by a deliberate decision record | `playbook/00-principles.md` |
| 2. Questions | The checks every project answers | Never; some apply only to some product types | `playbook/01-questions.md` |
| 3. Profiles | How one language, or one product type, answers each question | The technology changes | `profiles/` |
| 4. Project choices | Technology map, code tree, thresholds | Per project, in its own decision records | Each project's repo |

## The twelve principles

1. **What before how.** The owner approves the problem, requirements and journeys before any technology is chosen.
2. **See it before it's built.** Anything a person sees, hears or clicks is designed and signed off before the build plan.
3. **Every decision is written down with its reason,** what lost, and who decided (decision records).
4. **The brain is separate from the body.** Dependencies point one way; parts meet only through agreed contracts, and every outside library sits behind its own adapter.
5. **Same name, same place.** One name per feature across every layer; a map says where everything lives.
6. **Tests come first and are proven to catch bugs.**
7. **Machines enforce the rules that matter.** Nothing merges while a check is red.
8. **Every change gets an independent second reviewer;** the owner settles disagreements.
9. **Nothing sensitive leaks.** Secrets stay out of code; each project names what's sensitive and what protects it.
10. **Nothing is added without knowing who made it and why.**
11. **Small slices,** each finished (checks green, demoable, merged) before the next starts.
12. **Evidence over claims.** Nothing is called done without proof the owner can see.
