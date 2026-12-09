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
