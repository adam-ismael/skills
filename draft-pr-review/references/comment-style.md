# Comment style calibration

Use this reference when a comment needs more than two sentences, compares paths or cases, combines related findings, or risks sounding ambiguous or condescending.

## Contents

- [Separate investigation from communication](#separate-investigation-from-communication)
- [Lead with the bottom line](#lead-with-the-bottom-line)
- [Writing rules](#writing-rules)
- [Clarity for developers who use English as a second language](#clarity-for-developers-who-use-english-as-a-second-language)
- [Constructive tone](#constructive-tone)
- [Choose the shape from the evidence](#choose-the-shape-from-the-evidence)
- [Size the comment to the finding](#size-the-comment-to-the-finding)
- [Grouping test](#grouping-test)
- [Final ambiguity check](#final-ambiguity-check)

## Separate investigation from communication

The reviewer often needs a long trace to prove a short finding. Keep that trace in the review notes. Write the final comment around the behavior the author must change.

Do not reproduce the call graph. Do not inventory every class, function, query, and configuration value. Include a code identifier only when it does one of these jobs:

- It distinguishes the affected path from a safe path.
- It points to evidence that is outside the inline anchor.
- It makes the requested change precise.

Use the inline anchor as shared context. Remove an identifier when the author can verify the same claim without it.

Avoid an investigation transcript like this:

> `resolveInitialStatus()` calls `isComplete()`, which calls `restrictToContributorEditableAttributes()`. `AssignProductsToContributorOrganizationWriter` already calls `getOrganization()` before it creates the `Contributor`.

State the problem and the ask, then show the repeated work:

> **Each new product repeats the same two organization queries when the job assigns its initial status.** Reuse the organization data that the job already loaded.
>
> ```text
> for each of 100 products
>   query organization settings     # same result every time
>   query editable attributes       # same result every time
> → 200 queries where 2 would do
> ```

The short version preserves the trigger, repeated work, scale, and requested change. The private notes retain the function-level proof.

## Lead with the bottom line

An author should know the problem and the requested change after reading the first two sentences. The visual then lets them verify the claim without parsing a long paragraph.

1. The bold sentence states the problem as observable behavior.
2. The next sentence states the requested change.
3. A small visual shows the evidence. Use the `show-me` skill to choose the smallest view, and keep only formats that GitHub renders in a review comment: Markdown tables, small `mermaid` diagrams, and `text` or `diff` code blocks. Show-me's HTML files cannot be embedded in a comment.
4. One optional sentence states an impact that the visual does not already show.

A paragraph that compares two paths forces the reader to hold both behaviors and every identifier in memory while parsing long sentences. Avoid a paragraph like this:

> Only the serializer filters out requested fields that the product type does not define, so `Draft::missingRequiredFields()` reports such a field (for example `legacy_sku` in the integration test) as missing. The PR description says milestone 6 reuses this domain method to block publishing. A seller would then get a 422 for a field they cannot fill, while the form and the preview show nothing missing. We could pass the field codes the product type defines into the domain method, so the serializer and publishing share one rule.

Prefer the bottom line first and a table for the divergence:

> **Requested fields that the product type does not define count as missing in the domain method but not in the serializer.** Passing the type's field codes into `missingRequiredFields()` would let both paths apply one rule.
>
> | Requested field | Serializer (form and preview) | `missingRequiredFields()` |
> |---|---|---|
> | Defined by the type and empty | missing | missing |
> | Not defined by the type, such as `legacy_sku` | ignored | missing |
>
> A later change will use this method to block publishing, so a seller would get a 422 response for a field that the form never shows.

The revised comment moves the identifiers into the ask and the table, so the bold sentence describes behavior only. It also replaces "milestone 6" with what the milestone does, because the author of the code may not know the ticket's vocabulary.

Skip the visual when the finding has a single trigger and a single result that the bold sentence already states. A table with one row, or a diagram that only restates the sentence above it, makes the comment longer without making it clearer.

## Writing rules

The goal is a comment that the author understands on the first reading. Complete, natural sentences serve that goal better than either compressed fragments or a sequence of very short sentences.

- Write complete sentences with explicit subjects and verbs.
- Use active voice.
- Keep sentences concise, and let their length follow the content. Keep closely related facts, such as a trigger and its result, in one sentence when their relationship is clearer that way.
- Split a sentence when it needs a semicolon or a chain of dependent clauses to stay accurate.
- Use plain and literal words.
- Use one term for each concept.
- Avoid long noun stacks.
- Spell out an abbreviation at first use. If the term occurs once, use only the full term.
- State facts directly. State uncertainty only when evidence is incomplete.
- Do not open a sentence with a label and a colon, such as "The risk:", followed by a fragment.
- Do not add emphatic afterthoughts such as "Always." or closing remarks that restate the finding without adding information.
- Avoid rhetorical contrasts such as "not X, but Y" unless the contrast corrects a likely misreading of the code.

Visuals are exempt from the complete-sentence rule. Table cells, pseudocode, and diagram labels can be short phrases.

## Clarity for developers who use English as a second language

- Use common, literal words.
- Give every pronoun a clear referent. Name the function, value, request, or branch instead of relying on "this" or "it."
- Keep the trigger and result in the same sentence when possible.
- Do not use idioms, jokes, irony, sarcasm, metaphors, or cultural references.
- Avoid double negatives and long chains of dependent clauses.
- Keep necessary code identifiers exact even when the surrounding language is simple.

## Constructive tone

Describe evidence, not the author.

Avoid:

> Obviously, this helper needs to retry the request.

Prefer:

> A 429 response exits without a retry. Route the request through `_retry_request` so rate limits use the existing retry behavior.

Avoid second-person commands:

> You need to remove `attributesBatcher` from this type.

Prefer a shared, concrete ask:

> Omit `attributesBatcher` from the override type so callers cannot replace the derived value.

Do not add praise only to soften criticism. Friendly feedback can be direct.

## Choose the shape from the evidence

- **Confirmed repro:** Show the input and the observed result in a `text` block. Do not turn the finding into a question.
- **Divergent paths:** Show the cases in a table with one column per path.
- **Ordering or interaction problem:** Show the steps as a short call tree or a small Mermaid sequence diagram.
- **Existing pattern:** Point to the helper, test, or neighboring implementation that already handles the case.
- **Genuine unknown:** Make the bold sentence the question, and show only the evidence that prompted it.
- **Mechanical fix:** Introduce a suggestion block with the ask sentence when the exact replacement is safe and complete.
- **Structural fix that is too large for a suggestion block:** Show the target shape as a `diff` block of pseudocode.

## Size the comment to the finding

A small configured nit should usually fit in one sentence:

> Should we log a warning when this fails?

A substantive finding should contain only the information needed to verify and act:

> **This recompute rejects values that the pipeline accepts.** Run the pipeline's transformation before the recompute evaluates the groups.
>
> ```text
> subfamily = "90023006", rule pad(fill="0", length=9)
> pipeline   normalize_dataframe → "090023006" → accepted
> recompute  raw value          → "90023006"  → rejected
> ```

The comment states the divergence and the fix in two sentences, and the pseudocode shows the trigger and the observed results. It does not explain the reviewed line back to its author.

Keep the prose of a substantive finding to at most three sentences and about 60 words: the bold problem, the ask, and an optional impact sentence. The visual does not count toward that budget. Add prose only when the author cannot verify the claim from the visual. Remove any sentence that repeats the visual or only proves how much investigation the reviewer performed.

Before staging, delete each identifier in turn. Restore it only when the comment loses necessary evidence, scope, or a precise ask.

## Grouping test

Combine findings only when all of these are true:

- They share one root cause.
- One inline anchor gives the author enough context for every part.
- Grouping removes repetition without hiding another affected file or path.

When the grouped comment has distinct parts, open with a bold sentence that states the shared cause and a sentence that states the shared fix. Then show each affected path as a row in one table, or as one short paragraph that starts with a complete sentence naming the path. Keep unrelated causes separate.

## Final ambiguity check

Before staging, ask:

1. Does the bold opening sentence state the problem without requiring the rest of the comment?
2. Does the sentence after it state the requested change?
3. Can the reader identify the exact trigger and result from the visual or the bold sentence?
4. Does any prose sentence repeat what the visual shows, or chain several identifiers that the visual could hold?
5. Does each pronoun have one clear referent?
6. Does the wording distinguish observed behavior from inference?
7. Did any phrase imply that the answer or fix should have been obvious?
8. Does the comment contain an unnecessary identifier, abbreviation, project term, or cultural reference?
9. Is every prose sentence complete, and does every sentence add information?
