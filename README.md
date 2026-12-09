# Agent skills

This repository contains five [Agent Skills](https://agentskills.io/specification) and the global instruction file that I use with Claude Code and OpenAI Codex. A skill is a folder with a `SKILL.md` file that tells an agent how to carry out one kind of task. The agent loads it only when a request matches the skill's description.

## Skills

| Skill | What it does | Requirements |
|---|---|---|
| [`publishing-editor`](publishing-editor/) | Audits, edits, or drafts nonfiction. It combines a structural edit, which reorganizes a text around what the reader needs, with a surface pass that removes formulaic, AI-sounding prose. It can also produce an audit without rewriting. | None. The skill is plain Markdown. |
| [`draft-pr-review`](draft-pr-review/) | Reviews the current pull request in two evidence-focused passes, discards weak findings, and stages the remaining inline comments as a pending GitHub review that you submit yourself. | The `gh` CLI, authenticated, and Python 3. |
| [`pr-explainer`](pr-explainer/) | Builds a self-contained, interactive HTML page that explains the architecture and data flow of a pull request, branch, or commit range. In Claude, it publishes the page as a private artifact. | Python 3 and a local git checkout. |
| [`teach`](teach/) | Explains the problem, solution, and reusable lessons behind substantial work, with optional restatements, quizzes, and a running checklist of concepts. | None. |
| [`ui-sdk-web`](ui-sdk-web/) | Builds quick UI for artifacts, standalone HTML pages, and prototypes with the `@ui-sdk/web` web components. | Network access to the jsDelivr CDN. |

`draft-pr-review` and `pr-explainer` run shell commands, so they need an agent with terminal access, such as Claude Code or Codex. The other three skills work in any client that supports skills.

## Install

### Claude Code or Codex

Clone the repository and copy or symlink the skill folders that you want into your agent's skills directory:

```sh
git clone https://github.com/adam-ismael/skills.git
ln -s "$PWD/skills/publishing-editor" ~/.claude/skills/publishing-editor   # Claude Code
ln -s "$PWD/skills/publishing-editor" ~/.agents/skills/publishing-editor   # Codex
```

### Claude (claude.ai or the desktop app)

Download `publishing-editor.zip` from the [latest release](https://github.com/adam-ismael/skills/releases/latest). Open **Customize > Skills**, select **Add > Upload skill**, and choose the file. If the dialog accepts only `.skill` files, upload `publishing-editor.skill`, which has the same contents. Custom skills require a paid plan with code execution enabled.

### ChatGPT

Download `publishing-editor-plugin.zip` from the [latest release](https://github.com/adam-ismael/skills/releases/latest) and upload it as a plugin. This archive wraps the skill in the plugin layout that ChatGPT's upload requires, with a manifest at `.codex-plugin/plugin.json` and the skill under `skills/publishing-editor/`. Plugin and skill uploads depend on your ChatGPT plan and workspace settings.

## Releases

The [`Release publishing-editor`](.github/workflows/release-publishing-editor.yml) workflow publishes a new GitHub Release each time a commit on `main` changes `publishing-editor/` or its packaging script. Each release attaches three files:

- `publishing-editor.zip` is the skill archive for Claude. Its only top-level entry is the `publishing-editor/` folder.
- `publishing-editor.skill` is a byte-identical copy with the extension that Anthropic's `skill-creator` produces.
- `publishing-editor-plugin.zip` is the plugin archive for ChatGPT and Codex.

To build the same archives locally for any skill in this repository, run the packaging script. It requires Python 3 with PyYAML, and it validates the `SKILL.md` frontmatter against the Agent Skills specification before it writes anything:

```sh
scripts/package-skill.py <skill-dir> <output-dir> [--version 1.2.3] [--author NAME] [--repository URL]
```

## Global instructions

[`global/AGENTS.md`](global/AGENTS.md) holds the instructions that I load into every session. It covers how I want the agent to scope work, choose between candidate fixes, and write explanations. The file reflects my own preferences, so treat it as an example to adapt rather than a file to install unchanged. It lives in `global/` rather than at the repository root, because Claude Code and Codex load a root `AGENTS.md` as the project's own instructions.

I keep it in sync with [`scripts/sync-skills.sh`](scripts/sync-skills.sh), which symlinks `global/AGENTS.md` to `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` and links every skill folder into `~/.agents/skills` and `~/.claude/skills`. Run it with `--check` to verify the links without changing anything. The script refuses to overwrite a file that is not a symlink, an empty file, or an exact copy of `global/AGENTS.md`.

## License and credits

The repository is released under the [MIT License](LICENSE). `publishing-editor` adapts material from [Stop Slop](https://github.com/hardikpandya/stop-slop) by Hardik Pandya and [Humanizer](https://github.com/blader/humanizer) by Siqi Chen, both MIT-licensed. Their notices are in [`publishing-editor/licenses/`](publishing-editor/licenses/), and [`publishing-editor/references/sources.md`](publishing-editor/references/sources.md) records what was adapted and why. The global instructions refer to the [`show-me`](https://github.com/humanlayer/skills/blob/main/plugins/show-me/skills/show-me/SKILL.md) skill by Dex Horthy at HumanLayer, which this repository does not include.
