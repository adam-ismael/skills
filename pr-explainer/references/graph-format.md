# Graph document format

Read this file in full before you write `graph.json`. One document supplies every view and walkthrough step.

`build.py` rejects unknown fields and reports every error with its JSON path. All display text is plain text without HTML, Markdown, em dashes, or en dashes (backtick code spans are exempt).

## Minimal valid example

```json
{
  "schema_version": "0.4.0",
  "title": "Welcome email leaves the request path",
  "summary": "Signup now queues an event. A worker sends the welcome email later.",
  "provenance": { "base": "1111111", "head": "2222222", "inspected_on": "2026-09-11" },
  "lanes": [{ "id": "app", "label": "App", "subtitle": "request path and jobs" }],
  "nodes": [
    { "id": "signup", "label": "POST /signup", "kind": "route", "delta": "modified", "lane": "app",
      "summary": "Publishes an event instead of sending mail inline.",
      "files": [{ "path": "src/signup.ts", "start_line": 22, "end_line": 48, "revision": "head" }] },
    { "id": "worker", "label": "Welcome worker", "kind": "job", "delta": "added", "lane": "app",
      "summary": "Claims the event and sends the mail.",
      "files": [{ "path": "src/worker.ts", "start_line": 1, "end_line": 62, "revision": "head" }] }
  ],
  "edges": [
    { "id": "signup-worker", "from": "signup", "to": "worker", "label": "signup event",
      "kind": "event", "delta": "added",
      "files": [{ "path": "src/signup.ts", "start_line": 39, "end_line": 42, "revision": "head" }] }
  ],
  "flows": [],
  "views": [{ "id": "overview", "title": "Architecture", "lens": "architecture", "default": true, "scope": { "kind": "all" } }]
}
```

## Rules that apply everywhere

- An **ID** has at most 128 characters, starts with a letter or digit, and then contains letters, digits, `.`, `_`, `:`, `/`, or `-`. Each ID is unique within its collection. Message IDs are unique within their flow.
- **References** must resolve: node `lane`, edge `from` and `to`, flow `participants`, `layout.rank` keys, a data-flow view's `flow`, a step's `view` and focus, and message endpoints (which must be participants of their flow).
- `delta` is `added`, `modified`, `removed`, or `unchanged`. Every node, edge, flow, and message states one.
- The document needs at least one added, modified, or removed node, edge, or message. A changed flow alone does not count. Every changed node, edge, and message must appear in at least one view.
- An added edge or message cannot use a removed node, a removed one cannot use an added node, and a modified or unchanged one cannot use either.
- A flow `delta` summarizes its messages: unchanged means all unchanged, added means at least one added and none removed, removed means at least one removed and none added, modified means at least one changed.

## File references

| Field | Rule |
|---|---|
| `path` | Required. Repository-relative POSIX path, at most 240 characters, with no leading slash, backslash, `.`, `..`, empty segment, or `://` |
| `start_line` | Required. One-based integer |
| `end_line` | Optional. Integer not smaller than `start_line` |
| `revision` | `base` or `head` |

An element cites at most 20 references. Every added, modified, or removed node, edge, and message needs at least one. A removed element cites only `base`, an added element only `head`, and a modified element at least one `head` reference plus optionally `base`. An unchanged element can use `"files": []`. Every walkthrough step needs at least one reference.

## Top-level fields

| Field | Required | Rule |
|---|---|---|
| `schema_version` | Yes | Exactly `"0.4.0"` |
| `title` | Yes | At most 100 characters |
| `summary` | Yes | At most 480 characters. Also the artifact description |
| `favicon` | No | At most 16 characters |
| `provenance` | Yes | See below |
| `stats` | No | `{ "chips": [...] }` with 1 to 8 chips |
| `lanes` | Yes | 1 to 12 |
| `nodes` | Yes | 1 to 96 |
| `edges` | Yes | 0 to 192 |
| `flows` | Yes | 0 to 8 |
| `views` | Yes | 1 to 16 |
| `walkthrough` | No | `{ "steps": [...] }` |
| `layout` | No | `{ "rank": { "<node id>": 0 to 95 } }`. Rank hints only. Add one only to fix an audit problem that shorter text does not fix |

`provenance`: `base` (the merge base) and `head` are required, different, lowercase commit IDs of 7 to 40 hexadecimal characters. `inspected_on` is required (`YYYY-MM-DD`). `repository` is optional, at most 160 characters.

Chip: `label` (at most 28 characters), `value` (at most 24), and `tone`, all required. `tone` is `neutral` (plain border), `added`, `modified`, or `removed` (the delta color), or `hero` (the accent color, for the one chip that states the effect of the change). Include only verified statistics.

## Lanes, nodes, and edges

Lane order is left to right.

| Lane field | Required | Rule |
|---|---|---|
| `id`, `label` | Yes | `label` at most 32 characters |
| `subtitle` | Recommended | At most 64 characters. Say what runs or lives in the lane. `build.py` reports a lane without one as a defect |

| Node field | Required | Rule |
|---|---|---|
| `id`, `delta`, `lane`, `files` | Yes | `files` can be empty only when `delta` is `unchanged` |
| `label` | Yes | At most 52 characters, about 22 fit the box (20 in data-flow views) |
| `subtitle` | No | At most 72 characters, about 28 fit (25 in data-flow views) |
| `kind` | Yes | `service`, `app`, `module`, `function`, `route`, `job`, `queue`, `datastore`, `cache`, `external`, `ui`, `config`, `test`, `package`, `other` |
| `summary` | No | At most 320 characters. Shown when the reader selects the node |
| `badges` | No | Up to 6 unique strings of at most 24 characters. Do not restate the delta |

| Edge field | Required | Rule |
|---|---|---|
| `id`, `from`, `to`, `delta`, `files` | Yes | `files` can be empty only when `delta` is `unchanged` |
| `label` | No | At most 64 characters. About 16 fit between adjacent lanes, up to 24 where there is room. Not shown in data-flow views |
| `summary` | No | At most 320 characters, the same as a node `summary`. Shown when the reader selects the edge. Without it, the panel shows only the label, kind, and evidence |
| `kind` | Yes | `call`, `http`, `rpc`, `event`, `queue`, `data`, `dependency`, `render`, `other` |
| `emphasis` | No | `normal` (default), `hero`, or `muted`. At most two `hero` edges |
| `animated` | No | Boolean, default `false`. Reduced-motion mode disables it |

## Flows

| Flow field | Required | Rule |
|---|---|---|
| `id`, `delta` | Yes | |
| `title` | Yes | At most 80 characters. Not shown; the view title is |
| `participants` | Yes | 2 to 12 node IDs in display order |
| `messages` | Yes | 1 to 64 messages in execution order |

| Message field | Required | Rule |
|---|---|---|
| `id`, `from`, `to`, `delta`, `files` | Yes | `from` and `to` are participants of this flow |
| `label` | Yes | At most 72 characters |
| `kind` | Yes | `sync`, `async`, `return`, or `self`. A `self` message has the same source and target, and every other kind has different ones |
| `repeat` | No | Integer from 2 to 99, only for a verified count |
| `summary` | No | At most 240 characters |

## Views

Exactly one view sets `default: true`.

| View field | Required | Rule |
|---|---|---|
| `id` | Yes | |
| `title` | Yes | At most 80 characters |
| `lens` | Yes | `architecture` or `data_flow` |
| `default` | No | Boolean |
| `summary` | No | At most 240 characters. Shown in the detail panel when the view is active |
| `scope` | Architecture views | `{ "kind": "all" }`, or `{ "kind": "selection", "nodes": [...], "edges": [...] }` naming at least one. Without `edges`, a selection includes edges whose endpoints are both selected; a selected edge adds its endpoints |
| `flow` | Data-flow views | A flow ID. A data-flow view has no `scope` |

## Walkthrough

A walkthrough has 2 to 9 steps.

| Step field | Required | Rule |
|---|---|---|
| `id`, `view` | Yes | `view` is a declared view |
| `heading` | Yes | At most 100 characters. Also the tooltip and accessible name of the step button |
| `body` | Yes | At most 480 characters. Wraps in the step panel |
| `focus` | No | `{ "kind": "all" }` with no lists, or `{ "kind": "selection", ... }` with at least one ID. Architecture views take `nodes` and `edges`. Data-flow views take `messages` of that flow. Every focused element must be visible in the view |
| `files` | Yes | At least one file reference |

## Warnings

`build.py` prints warnings to stderr and still builds the page. The prefix tells you what to do.

- `defect:` lines must be fixed. They report text above the fit limits in the field tables, an edge label that the layout draws on a node or on another label, a lane without `subtitle`, a changed node without `summary`, a changed edge with neither `label` nor `summary`, a view without `summary` when the graph has more than one view, and more than one view or any flow without a walkthrough.
- `budget:` lines report a graph above a readability target: more than 9 nodes in one view, more than 4 views, more than 5 lanes, or more than 7 walkthrough steps. Cut elements. Keep a budget warning only when your result states why the change needs the size.
