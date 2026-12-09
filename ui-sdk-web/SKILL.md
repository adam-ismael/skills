---
name: ui-sdk-web
description: Build quick UI with @ui-sdk/web web components for artifacts, standalone HTML pages, and prototypes. Use whenever such a page needs UI components, unless the user names another component library. Do not use for UI inside an existing codebase.
---

# UI SDK web components

Use UI SDK web components (`@ui-sdk/web`) for quick UI in artifacts, standalone HTML pages, and prototypes. Do not use another component library unless the user asks for one.

1. Fetch https://data.jsdelivr.com/v1/packages/npm/@ui-sdk/web/resolved?specifier=latest to get the latest version.
2. Before building, read `https://cdn.jsdelivr.net/npm/@ui-sdk/web@<version>/docs/components.md`. It describes every component's composition, attributes, and events in one file. Read `docs/components/<name>.md` at the same path only when you need a component's examples. If `components.md` is missing, read `docs/llms.txt` at the same path instead.
3. Load the components with `<script type="module" src="https://cdn.jsdelivr.net/npm/@ui-sdk/web@<version>/browser/web.js"></script>`, pinned to that exact version.
4. Fetch `https://cdn.jsdelivr.net/npm/@ui-sdk/web@<version>/browser/web.css` and include it in the page itself rather than linking it from the CDN, because Claude artifact pages block outside stylesheets. For a multi-file artifact, publish it as one of the artifact's own files and link it with `<link rel="stylesheet" href="web.css" />`. For a single-file page, put its contents in a `<style>` tag.
5. Style with the `--ui-*` tokens and `data-slot` selectors from `web.css` rather than your own design tokens.
