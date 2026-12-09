# Worked example

Read this file only when you want to see a complete document with an orientation step, a data flow, a guard, and rejection paths. Open the fixture itself only when you need a complete `graph.json` to copy structure from.

## GitHub Actions now drafts wiki updates

The fixture models the wiki automation that the `poc-wiki` branch adds to `example-org/example-app`. It compares merge base `1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d` with head `9f8e7d6c5b4a39281706f5e4d3c2b1a098f7e6d5`.

Fixture: [examples/wiki-poc.json](examples/wiki-poc.json)

```bash
python3 <skill>/scripts/build.py <skill>/references/examples/wiki-poc.json /tmp/wiki-poc.html --audit
```

The build prints no warning, and the audit passes.

## Scope decisions

The branch adds a maintenance workflow, a labeler workflow, a test workflow, and a Python package. The fixture draws only the mechanism, which is the maintenance workflow's path from the GitHub API to the wiki pull request, in 9 nodes. Following the table in `SKILL.md`, it moves the rest into prose:

- The labeler and test workflows and the topic classifier reuse the mechanism's package, so the supporting-work step names them and cites their files.
- The wiki labels that the planner reads appear in the planner's summary.
- The schedule appears in the maintenance workflow's summary and as the first message of the data flow.
- The wiki state file that the edit verifier writes appears in the edit verifier's summary.

Because the whole path fits in one view, the fixture has one architecture view, which is the default, and one data-flow view for the Monday run.

## Writing decisions

The graph summary states what happened before the branch, what the maintenance workflow does now, and that a person still decides what reaches the repository. It defines the Claude step where the reader first meets it.

Each component keeps one name in every field, for example "edit verifier" and "wiki pull request", and labels spell out "pull request" as the prose does. The step about the context collector and the planner defines the last processed commit and the captured commit. The Claude step's step defines the completion report, and the supporting-work step introduces the Sunday run. Limits such as "at most 50 pull requests" replace adjectives such as "bounded".

Every summary and step body names the component or person that acts. The edge summaries say that a person merges the wiki pull request, and that the planner, not the plan, records which articles the Claude step may edit.

Only the hero edge from the planner to the Claude step has a label. Every other edge states its relationship in its `summary`.

## Delta decisions

The maintenance workflow, the package commands, the Claude step, and the wiki pull request are `added`. The wiki articles are `modified`, because the branch adds some articles and rewrites others. The GitHub API and the human reviewer are `unchanged` neighbours that place the automation in its operating environment. The diff removes nothing, so the fixture has no removed element.

## Walkthrough decisions

1. The orientation step uses the default view and cites the base revision of an article, because the reader needs to know that the articles live beside the code and that nothing updated them.
2. The headline step stays on the default view and focuses the planner, the Claude step, the edit verifier, and the wiki pull request.
3. The guard step opens the data flow directly after the headline, because the open-pull-request check runs before every stage.
4. Three steps follow the Monday run in execution order. Each states its rejection path where the code has one: the planner stops the run when more than five articles are affected, and the edit verifier's job fails without opening a wiki pull request.
5. The last step returns to the default view for the supporting work and says that the diagram does not draw it.
