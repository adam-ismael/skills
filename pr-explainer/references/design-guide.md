# Canvas design guide

Read this file only when a layout problem from the audit or a budget warning from `build.py` remains after you have deleted the reported edge labels and shortened the reported text, or when you change `assets/explainer.html`. `SKILL.md` owns the procedure and the budget, and `writing-guide.md` owns all reader-visible text.

## Fix a budget warning

`build.py` warns when a view shows more than 9 nodes, the graph has more than 4 views or more than 5 lanes, or the walkthrough has more than 7 steps.

| Warning | First correction |
|---|---|
| A view shows more than 9 nodes | Move nodes that only prove a file changed into a summary or the supporting-work step. If the path still needs more, use the two-level canvas from `SKILL.md`: group components into one overview node, and give the group its own focused view |
| More than 4 views | Merge views that show substantially the same elements, and drop a data-flow view whose order adds nothing to its architecture view |
| More than 5 lanes | Merge lanes that do not mark a system, runtime, process, or ownership boundary that matters to the change |
| More than 7 walkthrough steps | Merge stages that make the same claim, or move a consequence into the last mechanism step |

Useful lanes include a browser, API, worker, and data store; separate applications or services; a workflow runner, local process, and external service; or trust boundaries that affect the change. Top-level folders are lanes only when they are real system boundaries.

## Fix a layout problem

Prefer a content fix to a `layout.rank` hint. A rank, from 0 to 95, can separate nodes that automatic placement puts on the same line, but it must not encode the whole diagram.

| Problem | First correction |
|---|---|
| Node text crosses its box border | Shorten the label and move the identifier to the subtitle or summary |
| An edge label overlaps a node or another label | Delete the label and keep the relationship in the edge `summary` |
| Too many crossing edges | Cut nodes, then split the path into a narrower focused view |
| Default view fits only below 50 percent zoom | Cut nodes or use the two-level canvas. Zooming out does not fix a view that holds too much |
| Walkthrough focus covers more than 80 percent of its view | Split the claim, or move the step to a narrower view |
| Walkthrough focus selects nothing visible | Focus only elements that the step's view shows |
| Node labels still collide after a content fix | Add one `layout.rank` hint and rerun the audit |

## Template checks

Run these checks only when you change `assets/explainer.html`, in a browser at desktop and narrow widths:

- Every view fits, pans, and zooms, and Fit restores the whole selected view.
- Delta badges and line styles remain clear in light and dark themes without relying on colour alone.
- Selecting an element opens its summary and file references.
- Previous, next, play, pause, and keyboard controls agree on the active step, and reduced-motion mode removes autoplay and camera travel.
- The page makes no network request and reports no console error.
- `python3 <skill>/scripts/build.py <skill>/references/examples/wiki-poc.json <temporary path>.html --audit` exits with 0.
