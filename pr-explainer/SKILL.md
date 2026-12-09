---
name: pr-explainer
description: Create a local, self-contained (and, in Claude, published as a private artifact) interactive code-change canvas from repository evidence. Use for visual, animated, or PR Lens-style explanations of a pull request, branch, or commit range. Do not use for ordinary text explanations, code review, or changes without meaningful architecture or data flow.
metadata:
  author: adam
  version: "0.6.0"
  argument-hint: "[pull request number | branch | commit range] [focus]"
---

# PR explainer

Create one local HTML canvas that explains a code change to a reader who has not read the diff. After one pass, the reader should know how the affected part of the system works and what the change does to it.

The canvas covers one mechanism: the path of components that the change creates or alters, the unchanged neighbours on that path, and any ordered data flow that matters.

## Boundaries and tools

- Keep the source checkout and GitHub read-only.
- Write `graph.json` and the generated HTML to the requested location, or else to a temporary directory outside the checkout.
- Use local Git for repository data. For GitHub data and for a browser, follow the tool instructions of the host and the target repository.
- Do not post or edit a GitHub comment, call a model-provider service, install a renderer package, or add a runtime dependency.
- The local HTML file is the source of truth. It must work without network access.

## Resolve the change

1. Resolve the exact head commit and the base. For a branch or pull request, the base is the merge base of the target branch and the head, not the current tip of the target branch. For one commit, the base is its first parent. For a range `A..B`, the base is `A`.
2. Run `git diff --stat --find-renames <base>...<head>` and choose the mechanism from the file list before you read any hunk.
3. Read the full hunks on the mechanism path, with their tests, configuration, and callers. Read unchanged direct neighbours when they explain the blast radius. When the change alters behaviour and the diff context does not show what the code did before, read the base version of that file.
4. For the other changed files, read only enough to name the work in the supporting-work step.
5. Record the full base and head commit IDs, the inspection date, and the repository when available in `provenance`.

Use pull-request and issue descriptions to learn what the author intended, and confirm each behaviour claim in the code. If the change contains unrelated mechanisms, follow the user's focus, or else select one and state that focus in the result.

## Plan the views

Read [references/graph-format.md](references/graph-format.md) before you write `graph.json`. It defines every field and limit.

Each view shows at most 9 nodes, and the graph has at most 4 views and 5 lanes. Before you add a node, ask what the reader loses without it. If the only loss is knowing that a file changed, describe the change in prose:

| Kind of change | Where it goes |
|---|---|
| Registry, route table, or build configuration entry | The `summary` of the node it registers |
| Provider, wrapper, or container component | The `summary` of the node it wraps |
| Helper that one drawn node calls | The `summary` of the calling node |
| Domain model that the change only reads | The `summary` of the code that reads it |
| Refactor, extraction, configuration, test scaffolding, or a second workflow that reuses the mechanism | The supporting-work walkthrough step, with citations |

When the path fits in 9 nodes, make one architecture view the default. Add a data-flow view only when the order of calls or state changes explains the change.

When the path needs more than 9 nodes, build the canvas in two levels:

1. Make the default view an overview that shows the whole path at a coarse grain within 9 nodes. Draw a group of components that act together as one node, and name its members in that node's summary.
2. Add one focused view for each part that needs detail. A focused view is an architecture view whose `scope` selects that part's nodes and the neighbours where it connects to the rest, or a data-flow view of that part's ordered interaction. The group node and its member nodes can coexist in the graph, because each view selects only its own nodes.
3. Start the walkthrough on the overview, then move into each focused view in path order. The first step on a focused view states which overview node or edge it expands.

When you model what you keep:

- Use one graph for every view, and reuse node IDs as data-flow participants.
- Show every changed node, edge, and message in at least one view. Include an unchanged neighbour only when the changed path runs through it or ends at it.
- Use lanes for system, runtime, process, or ownership boundaries, not for folders. Order lanes in the direction that the request or data travels.
- Mark the relationship that the change adds or alters most as the hero edge with `"emphasis": "hero"`, and add a second only for two equal paths.
- In a data flow, order participants so that messages read left to right, list messages in execution order, and use `sync` for a blocking call, `async` for deferred work, `return` for a response, and `self` for work within one participant.
- Let the renderer place elements. Add a `layout.rank` hint only when the audit reports a problem that shorter text or a narrower view cannot fix.

## Write the text

Read [references/writing-guide.md](references/writing-guide.md) before you write any text field. It holds the rules for the title, summaries, labels, and walkthrough, and the pre-build check.

Unless the user names a different audience or focus, the reader is an engineer who is new to the affected subsystem. They know general engineering terms, but not this codebase's names, its history, or how the code behaved before the change.

Give a nontrivial change a walkthrough. A change is nontrivial when it has several changed parts, more than one view, or a data flow.

## Evidence

- Give every added, modified, or removed node, edge, and message at least one file reference, and give every walkthrough step at least one. Cite added elements against `head`, removed elements against `base`, and modified elements against `head`, adding `base` when the previous behaviour matters.
- Use repository-relative paths and exact line ranges at the cited revision. Take line numbers from the file at that revision, for example with `git show <rev>:<path> | grep -n '<symbol>'`, and do not estimate a range.
- Delete a behaviour claim that you cannot cite. Do not call a change secure, validated, isolated, or safe unless the cited implementation establishes that property.

## Build and inspect

1. Write `graph.json`, then run the pre-build check in the writing guide and rewrite the text until the check passes.
2. Run `python3 <skill>/scripts/build.py graph.json out.html --audit`. The command validates the graph, prints warnings, writes the HTML, and runs the layout audit in a headless browser. Do not run `--check` first, and do not edit the generated HTML.
3. Fix every validation error and every fit, layout, and missing-text warning, then run the command again. A budget warning about nodes per view, views, lanes, or walkthrough steps may remain only when you state the reason in your result. Read [references/design-guide.md](references/design-guide.md) only when a layout problem or budget warning remains after you have applied the label rules in the writing guide.
4. Act on the exit code:

| Exit code | Meaning | Action |
|---|---|---|
| 0 | Built, and the audit found no problems | Continue |
| 1 | Invalid graph, or a read or write failure | Fix the printed error |
| 2 | Usage error | Correct the command |
| 3 | The audit found layout problems | Fix each printed problem, then rerun |
| 4 | The audit did not run | Pass `--browser <path>` or set `PR_EXPLAINER_BROWSER`, then use the browser fallback if it still does not run |

Do not open a browser or take a screenshot after exit code 0, unless the user asks for visual verification or you changed `assets/explainer.html`, whose checks the design guide lists.

In the browser fallback, open the HTML at 1440 by 900 pixels with the browser tool that the host provides, evaluate `window.prExplainerAudit()`, and fix every entry in each `problems` list. Rebuild, reload, and evaluate again after each correction. If no browser tool works after one retry, name the checks that did not run. Do not claim visual verification unless the audit exited with 0 or the fallback audit returned no problems.

## Publish

Publish when the host provides an `Artifact` tool, as Claude Code and claude.ai do, unless the user or the task asks for a local-only result or says not to publish. A requested output path alone does not make the result local-only.

1. Publish only a page that passed the checks above, and publish the generated HTML file itself without copying, rewriting, or restyling it.
2. Use the graph `summary` as the `description` and `diagram` as the `icon`.
3. After a correction, rebuild the same local path and publish it again, which keeps the same link.

The artifact is private by default. Do not share it on the user's behalf.

## Output

Return the paths of `graph.json` and the HTML file, the artifact link if any, the base and head commits, the reader you assumed, how the audit ran, the reason for any remaining budget warning, and any question that the evidence could not answer, such as the motive for the change.
