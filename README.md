# Personal Agent Configuration

A personal collection of shared instructions and reusable skills for AI coding tools.

`AGENTS.md` is the source of truth for global instructions. The sync script links it to each installed agent's expected location:

- `~/.claude/CLAUDE.md` when `~/.claude` exists.
- `~/.codex/AGENTS.md` when `~/.codex` exists.

## Syncing local installs

Run `./scripts/sync-skills.sh` after cloning or updating this repository. The script links the shared instructions and managed skills into the installed agent homes.

Skills always link into `~/.agents/skills`. They also link into `~/.claude/skills` when `~/.claude` exists. The script automatically discovers each top-level directory that contains a `SKILL.md` file.

Use `./scripts/sync-skills.sh --check` to verify the links without changing anything. The script refuses to overwrite a real file or directory.

During the first migration, the script replaces an empty instruction file or an exact copy of `AGENTS.md`. It refuses to replace conflicting content.

## Releases

The `Release publishing-editor` workflow publishes the `publishing-editor` skill as a GitHub Release each time a commit on `main` changes `publishing-editor/`. Each release is tagged `publishing-editor-v<YYYY.MM.DD-HHMMSS>-<short SHA>`, using the UTC commit time, and attaches two files with identical contents: `publishing-editor.zip` and `publishing-editor.skill`. Both archives contain the `publishing-editor/` directory as their only top-level entry. Download them from the repository's Releases page, which requires read access to the repository while it is private.

To install the skill in Claude (claude.ai or the desktop app), open Customize > Skills, select Add > Upload skill, and choose `publishing-editor.zip`. If the upload dialog accepts only `.skill` files, choose `publishing-editor.skill` instead.

To install the skill in ChatGPT, open Skills, select Add > Upload from your computer, and choose `publishing-editor.zip`. ChatGPT offers skills only in Business, Enterprise, Healthcare, and Edu workspaces, subject to workspace settings. OpenAI's help center does not document the upload format, so this archive follows the layout that OpenAI's Skills API requires: one top-level folder that contains `SKILL.md`.

To build the same archives locally for any skill in this repository, run `scripts/package-skill.py <skill-dir> <output-dir>`. The script requires Python 3 with PyYAML. It validates the `SKILL.md` frontmatter against the [Agent Skills specification](https://agentskills.io/specification) before it writes the archives.
