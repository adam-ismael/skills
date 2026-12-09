# Personal review checklist

Scan for these items in addition to correctness, tests, security, and performance. The style items are explicit personal preferences and therefore exceptions to the workflow's rule against generic style comments. Raise one only when it clearly applies. Keep it short, optional, friendly, and easy for an ESL developer to understand. Do not present a preference as a defect.

## Style & structure

- **Prefer immutability** — favor immutable/non-mutating operations when a language offers them. In JS especially: `map`/`filter`/`reduce`/spread over in-place `push`/`splice`/reassignment; `const` over `let`; avoid mutating function arguments or shared objects.
- **Early returns over nesting** — flag deeply nested `if` blocks where guard clauses / early returns would flatten the flow. Prefer returning early on the exceptional case rather than wrapping the happy path in a conditional.
- **Avoid `else` when avoidable** — if an `if` branch returns/throws/continues, the `else` is usually unnecessary and the following code can dedent. Only keep `else` when it genuinely clarifies mutually-exclusive branches.

## Risk & correctness

Always give the diff an extra pass with these risks in mind. These can justify a correctness comment even when the changed path works in the author's immediate example:

- **Regressions** — could this change break existing behavior elsewhere? Look at callers of anything modified, changed defaults, altered return shapes, and edge cases (null/empty/error paths) the old code handled that the new code might not.
- **Footguns** — anything that works now but is easy for the next person to misuse or break: silent fallbacks, implicit assumptions about input, mutable shared state, ordering dependencies, off-by-one boundaries, error-swallowing.
- **Codebase weirdness** — does this fit how the rest of the codebase does things, or does it quietly diverge from an existing pattern/util/convention? Flag reinvented wheels and one-off approaches where a shared helper already exists.

<!-- Add new personal nits below. Keep each as: **short name** — one-line description of what to look for. -->

- **Loop idiom** — prefer `while (true)` or `do...while` over the `for (;;)` infinite-loop spelling; flag `for (;;)` as an unfamiliar idiom that makes readers pause, and suggest the more common form (same behavior, just clearer).
