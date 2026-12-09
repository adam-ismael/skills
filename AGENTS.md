# Working on this repository

This repository holds Agent Skills (each top-level folder with a `SKILL.md`) and the user's global instructions in `global/AGENTS.md`. `global/AGENTS.md` is not this repository's project file, so do not apply it as project rules here beyond what is already loaded globally.

- After you add, rename, or remove a skill, or change `global/AGENTS.md`, run `scripts/sync-skills.sh --check` to confirm the installed symlinks.
- Before you commit a change to a skill, run `scripts/package-skill.py <skill-dir> "$TMPDIR/skill-check"` to validate its frontmatter.
- Run the `pr-explainer` tests with `python3 -m pytest -q` from `pr-explainer/` after changing that skill.
- A change on `main` to `publishing-editor/` or `scripts/package-skill.py` publishes a new GitHub Release.
