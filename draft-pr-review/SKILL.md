---
name: draft-pr-review
description: Understand the intent and design of the current pull request (PR) or branch, review its implementation in two evidence-focused passes, prune weak findings, write clear and constructive inline feedback, stage it as an unsubmitted PENDING GitHub review, and recommend whether to approve, comment, or request changes. Use when the user asks to review a PR or branch and stage a draft or pending review, run their usual review flow, draft a review, post pending review comments, or stage verified inline comments without submitting them.
---

# Draft pull request review

Review, verify, write, polish, revalidate, stage, and recommend an outcome. Never submit the review.

## Core principles

- Optimize for useful feedback, not comment count.
- Prefer the smallest sufficient change, not the fewest lines. Treat production code, tests, fixtures, helpers, configuration, and dependencies as maintained code. Keep an addition only when it serves a verified requirement or provides concrete safety, clarity, operability, or diagnostic value.
- Review the change as a solution to a problem, not only as a collection of edited lines. Understand the intended outcome, assess whether the chosen approach fits the codebase, and consider simpler or safer alternatives.
- Ground approach feedback in concrete tradeoffs. Do not ask for a rewrite merely because another design is possible or more familiar.
- Treat every initial finding as a claim to verify.
- Write for a technical reader who may use English as a second language.
- Apply the writing rules in Phase 3.
- Use exact identifiers only when they help the author verify or fix the finding.
- Do not use humor, irony, sarcasm, metaphors, or cultural references in final comments.
- Avoid vague pronouns, stacked clauses, and rhetorical questions.
- Be constructive without sounding condescending. Never use "obviously," "simply," "clearly," "just," "easy," or language that judges the author's competence. Do not use a praise sandwich.
- Use a friendly, casual tone when it suits the team relationship. Use "we" when a subject is useful, but do not force it into every comment. Avoid second-person instructions.
- Keep GitHub and the reviewed checkout read-only until the final staging command. Use a temporary copy for focused repros that require edits. Never submit an approval, comment-only review, or request-changes review; never merge the PR or edit the reviewed checkout. The final outcome is a recommendation to the user, not a GitHub action.

## Phase 1: Resolve the target, understand the change, and review it

1. Run `gh pr view --json number,title,body,headRefName,baseRefName,headRefOid,url`.
2. If a PR exists, record `headRefOid` as `reviewed_head`. Review that exact commit. Check whether local `HEAD` matches it; if not, inspect the recorded commit directly. Do not mix uncommitted working-tree changes or later local commits into the PR review.
3. If no PR exists, record `git rev-parse HEAD` as `reviewed_head`. Resolve the default branch with `gh repo view --json defaultBranchRef -q .defaultBranchRef.name` and review `<base>...<reviewed_head>`. Continue through composition, but do not attempt GitHub staging because there is no PR.
4. Check the available skills and the repository's `.agents/skills/`, `.codex/skills/`, and `.claude/skills/` directories for a project-scoped code-review skill. If one exists, apply it with an explicit constraint: review only the recorded branch or commit and do not write to GitHub. Do not recursively invoke this skill.
5. Establish the change's purpose before judging its implementation. Read the PR title and body, linked issue or specification when available, relevant domain documentation, and the tests that express the intended behavior. Treat prose as context rather than proof; reconcile it with the diff and existing behavior.
6. Inspect the base implementation and nearby code before focusing on individual changed lines. Identify the problem being solved, observable behavior, constraints, invariants, and the responsibilities or data flow affected by the change. Continue tracing until the chosen approach can be explained in plain language.
7. Assess the approach across the whole change. Check whether it uses the right abstraction boundary, reuses existing concepts and helpers, introduces unnecessary state, coupling, indirection, or dependencies, fits established codebase patterns, and remains testable and operable. Consider realistic alternatives, including doing less, and compare their tradeoffs against the apparent requirements.
8. Inspect the full diff and the changed files as they exist at `reviewed_head`. Trace relevant callers, tests, configuration, shared helpers, and downstream behavior.
9. Run a subtraction pass across the diff. Look for obsolete scaffolding, duplicate paths, speculative flexibility, and code that served an intermediate implementation but no longer serves the final behavior. Recommend removal only when a smaller option preserves verified requirements, correctness, clarity, safety, and operability.
10. When the diff adds, changes, or deletes tests, or directly makes an existing test obsolete, read [references/test-value.md](references/test-value.md) and apply its test-value pass. Limit this pass to changed tests and directly obsoleted nearby tests. Do not expand the review into a repository-wide cleanup.
11. Scale the review effort to the change. Review a small, low-risk diff directly. For a large or risky diff, use available review subagents for only the relevant concerns, such as correctness, tests, security, performance, or design. Give each subagent the same exact commit, relevant problem context, and no-write constraint.
12. Read [references/personal-checklist.md](references/personal-checklist.md) and apply it to the diff.
13. Keep implementation and approach findings as raw notes. Do not write final comment text yet.

## Phase 2: Verify and prune

Re-check every finding against `reviewed_head`.

- Confirm the file and anchor. Trace at least one level deeper when behavior depends on callers, configuration, serialization, state transitions, or another code path.
- For an approach finding, confirm that the current design creates a concrete correctness risk, unnecessary complexity, maintenance burden, or inconsistency. Check that the proposed direction satisfies the known requirements and improves a material tradeoff.
- For a removal finding, confirm that the candidate serves no distinct requirement, contract, or diagnostic purpose and mitigates no distinct risk. Show that the smaller change still supplies every required behavior and protection. Similar structure, shared line coverage, or a passing suite after removal do not prove redundancy.
- Prefer a focused repro or test over inference when practical. Put any throwaway edits in a temporary copy based on `reviewed_head`. Do not edit the reviewed checkout.
- Record whether the finding was confirmed by execution or by code inspection. Match the comment's confidence to that evidence.
- Drop findings that are wrong, already handled, speculative, duplicated, or unlikely to change what the author does next. Drop approach feedback that amounts only to taste, familiarity, or the existence of a different solution.
- Drop generic style opinions. Explicit items in the personal checklist are the exception: keep a configured nit when it clearly applies, and present it as a short optional question rather than a correctness defect.
- Merge duplicate findings. Group related findings later only when one root cause and one inline anchor can support them without hiding affected code.

If no findings survive, do not create an empty pending review. Skip comment composition and staging, then continue to the recommendation phase.

## Phase 3: Compose inline comments

Write each comment so the author can understand and verify it without reconstructing the review. Lead with the bottom line, keep the prose very short, and let a small visual carry the evidence. Separate the parts with blank lines:

1. Open with one bold sentence that states the problem as observable behavior. Keep code identifiers out of this sentence unless the problem cannot be stated without one.
2. In the next sentence, state the requested change. When the fix is an exact replacement, introduce a suggestion block with this sentence instead.
3. Show the evidence as a small visual. Load the `show-me` skill when it is available and choose the smallest view that makes the point: a Markdown table for diverging paths or cases, a `text` code block for pseudocode or a call tree, a `diff` code block for a before-and-after shape, or a small `mermaid` diagram for an interaction. Use only these formats because GitHub renders them inside a review comment; do not use show-me's HTML files. Keep a visual to about five rows, nodes, or lines. Skip it only when the finding has a single trigger and a single result that the bold sentence already states.
4. Add one sentence of impact when the bold sentence and the visual do not already make the consequence clear.

For a genuine question, the bold sentence is the question, and the rest of the comment gives only the evidence that prompted it. For an approach concern, the bold sentence names the concrete cost of the current design, the ask proposes the direction briefly, and the visual compares the current shape with the proposed one. A configured nit stays one sentence and needs none of this structure.

- Keep the investigation trace in the raw notes. Do not narrate a call chain or list every class, function, and query that led to the finding. Summarize the trace as observable behavior, such as "each product repeats two organization queries."
- Treat the inline anchor as context. Name a code identifier only when it distinguishes the affected path, proves a divergence, or makes the ask precise. If the comment stays clear and verifiable without an identifier, remove it.
- Keep prose about behavior. Put the identifiers that the author needs in the visual or the ask, and aim for at most one code identifier in each prose sentence. When a sentence needs several identifiers to stay accurate, turn the comparison into a visual instead.
- Do not use a project term from the PR description or ticket, such as a milestone or phase name, unless the comment says what the term means. Describe the planned behavior instead when the term adds nothing.
- For an approach concern, show why the proposed direction improves the tradeoff, and ask about constraints when missing context could justify the current design.
- Apply these writing rules:
  - Write complete sentences with explicit subjects and verbs in prose. Do not use sentence fragments, label-and-colon openers such as "The risk:", or emphatic afterthoughts such as "Always." Table cells, pseudocode, and diagram labels can be short phrases.
  - Use active voice and plain, literal words.
  - Keep sentences concise, but let their length follow the content. Keep a trigger and its result in one sentence when that makes their relationship clearer. Split a sentence when it needs a chain of dependent clauses to stay accurate.
  - Use one consistent term for each concept.
  - Avoid noun stacks, idioms, rhetorical questions, rhetorical contrasts such as "not X, but Y", and unnecessary abbreviations.
  - Spell out an abbreviation at first use. If the term occurs once, use only the full term.
  - Name the subject when a pronoun has no single clear referent.
  - State confirmed facts directly. Mark a real uncertainty as uncertain.
  - Do not end a comment by restating the finding in a shorter sentence or with a remark that adds no information.
- Preserve exact values, paths, test names, and code identifiers that are necessary evidence. Do not preserve technical tokens merely because they appeared in the investigation.
- State a confirmed finding directly. Use a question only for a genuine unknown or an optional personal nit. Do not weaken confirmed evidence into a question for politeness.
- Make the ask concrete. Use a GitHub suggestion block when an exact replacement is shorter and safer than prose.
- Keep unrelated causes in separate comments. Keep findings on different files or anchors separate unless one anchor can explain the complete shared cause.
- Keep a configured nit to one sentence, usually under 25 words. Keep the prose of a substantive finding to at most three sentences and about 60 words, which covers the bold problem, the ask, and an optional impact sentence. Move any further evidence into the visual, which does not count toward that budget. Exceed this target only when the author cannot verify the finding otherwise.
- Run a deletion test before polishing. Remove each sentence and identifier in turn. Keep it only if its removal hides the problem, ask, evidence, scope, or impact. Remove any prose sentence that only repeats what the visual shows.
- Do not add ratings, severity footers, summary comments, tutorial language, guesses about intent, or padding.
- Do not use em dashes in final comments.

Consult [references/comment-style.md](references/comment-style.md) when a comment needs more than two sentences, compares paths or cases, combines related findings, or still feels ambiguous or too sharp.

## Phase 4: Polish the comment bodies

After composing the final bodies, assign each one a stable ID and put all bodies in one ordered batch. If `publishing-editor` is installed, apply it once to the complete batch as a conservative combined edit in embedded mode, so that it returns only the final text.

Treat it as a copy editor. In the invocation, require the editor to preserve the number and order of comments; stable IDs; technical meaning and confidence; code identifiers; paths; line numbers; values; repro results; requested fixes; Markdown, including the bold opening sentence, tables, Mermaid diagrams, and code blocks; and suggestion blocks. Require the editor to leave the content of tables, diagrams, and code blocks unchanged. Require the Phase 3 writing rules. Do not let the editor add, remove, merge, or split findings. Do not let the editor add facts, identifiers, abbreviations, call-path detail, idioms, humor, metaphors, cultural references, or "you." Do not let the editor turn a confirmed statement into a question.

If the delegated skill runner exposes model selection, use the least expensive model that can reliably preserve technical tokens. Otherwise, use the current model. Do not pause or spawn extra work solely to obtain a cheaper model.

Compare the polished batch with the Phase 3 draft. Restore any changed technical detail, missing evidence, altered confidence, or reordered comment. Re-run the Phase 3 deletion and language checks before staging.

## Phase 5: Revalidate before staging

Skip staging when no PR exists.

1. Fetch the PR head SHA again. If it differs from `reviewed_head`, inspect the new commits and re-run verification, composition, polishing, and anchor checks against the new head.
2. Confirm every target is represented in the PR diff. Use `RIGHT` for added lines or visible right-side context and `LEFT` for removed lines. A line number from the current file is not enough by itself.
3. Anchor an approach concern on the changed line that introduces or best represents the design decision. Do not use an arbitrary nearby line. If no honest inline anchor exists, leave the concern unstaged and report it to the user.
4. Do not silently drop any other comment that cannot be anchored. Report it, choose a valid related diff anchor when one exists, or leave it unstaged.
5. Keep the final payload inline-only. Do not add a top-level review summary.

## Phase 6: Stage a PENDING GitHub review

Use [scripts/stage_pending_review.py](scripts/stage_pending_review.py). It checks the reviewed head, diff anchors, empty input, and an existing pending review before it writes anything. It omits the GitHub `event` field and verifies that the created review is `PENDING`.

Write a temporary JSON file with this shape:

```json
{
  "reviewed_head": "<exact SHA reviewed>",
  "comments": [
    {
      "path": "relative/path.py",
      "line": 123,
      "side": "RIGHT",
      "body": "Comment text"
    }
  ]
}
```

For a multiline comment, also include `start_line` and `start_side`. Use the PR's current path for renamed files.

Run the read-only validation first, then stage:

```bash
python scripts/stage_pending_review.py --repo OWNER/REPO --pr NUMBER --input COMMENTS.json --dry-run
python scripts/stage_pending_review.py --repo OWNER/REPO --pr NUMBER --input COMMENTS.json
```

Delete the temporary input file after the command. If the helper finds an existing pending review, do not delete or replace it; give the user its URL and continue to the recommendation phase without staging another review. After a successful write, give the user the returned review URL so they can inspect and submit it manually.

## Phase 7: Recommend the review outcome

Recommend exactly one GitHub outcome after reviewing, even when no comments were staged. Never submit the outcome.

- Recommend `APPROVE` when no findings remain. Also recommend `APPROVE` when the overall approach is sound and every required change is scoped, low risk, straightforward to implement, and easy to verify. Use this pre-approval convention only when unresolved review conversations block merging. Approval means the remaining comments can be trusted to gate the small follow-up work; it does not mean the comments are optional.
- Recommend `COMMENT` when the feedback is non-blocking, or when genuine questions must be answered before there is enough evidence to approve or request changes. Do not use `COMMENT` for a known merge blocker.
- Recommend `REQUEST_CHANGES` when the current change should not merge and pre-approval would be unsafe. Examples include an unsound overall approach, security or data-integrity risk, a broken external contract, a broad or non-local correction, a fix that is difficult to verify, or a repository where unresolved conversations do not reliably block merging. Do not request changes for style preferences or optional improvements.

Report the recommendation after the pending-review URL, with one short rationale naming the deciding risk or why pre-approval is safe. Keep it out of the staged review body.

## Notes

- If verified findings already exist from earlier in the conversation, start at Phase 2.
- Append a preference to [references/personal-checklist.md](references/personal-checklist.md) only when the user explicitly asks to save it as a recurring check.
- Leave the repository and working tree unchanged.
