#!/usr/bin/env python3
"""Validate a skill directory and package it as an uploadable archive.

Usage:
    scripts/package-skill.py <skill-dir> <output-dir>

The script checks the SKILL.md frontmatter against the Agent Skills
specification (https://agentskills.io/specification) and the Claude
requirements (https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).
It then writes two byte-identical ZIP archives to <output-dir>:

    <name>.zip    for claude.ai, Claude Desktop, ChatGPT, and the APIs
    <name>.skill  the extension that Anthropic's skill-creator produces

Each archive contains the skill directory as its single top-level entry,
so SKILL.md sits at <name>/SKILL.md. The archive is reproducible: files are
added in sorted order with a fixed timestamp and fixed permissions, so the
same input always produces the same bytes.

The script requires PyYAML.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import sys
import zipfile
from pathlib import Path

import yaml

# Limits and rules from the Agent Skills specification and the Claude docs.
NAME_MAX = 64
DESCRIPTION_MAX = 1024
NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
RESERVED_NAME_WORDS = ("anthropic", "claude")
XML_TAG_PATTERN = re.compile(r"<[^>]+>")
ALLOWED_FIELDS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}

# Operating-system and tool clutter that never belongs in a skill archive.
EXCLUDED_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini", ".git", "__pycache__"}
EXCLUDED_PREFIXES = ("._",)  # AppleDouble resource-fork files
EXCLUDED_SUFFIXES = (".pyc", ".pyo", ".swp", "~")

# ZIP timestamps cannot predate 1980. A fixed value keeps the output reproducible.
FIXED_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
FILE_MODE = 0o100644


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def read_frontmatter(skill_md: Path) -> dict:
    text = skill_md.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not match:
        fail(f"{skill_md} does not start with a YAML frontmatter block")
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as error:
        fail(f"{skill_md} has invalid YAML frontmatter: {error}")
    if not isinstance(data, dict):
        fail(f"{skill_md} frontmatter must be a YAML mapping")
    return data


def validate(skill_dir: Path) -> str:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        fail(f"{skill_md} does not exist")
    frontmatter = read_frontmatter(skill_md)

    errors = []
    unknown = sorted(set(frontmatter) - ALLOWED_FIELDS)
    if unknown:
        errors.append(f"unsupported frontmatter fields: {', '.join(unknown)}")

    name = frontmatter.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append("'name' is missing or empty")
    else:
        if len(name) > NAME_MAX:
            errors.append(f"'name' has {len(name)} characters; the limit is {NAME_MAX}")
        if not NAME_PATTERN.match(name):
            errors.append(
                f"'name' {name!r} must use lowercase letters, digits, and single "
                "hyphens, and must not start or end with a hyphen"
            )
        if any(word in name for word in RESERVED_NAME_WORDS):
            errors.append(f"'name' {name!r} contains a reserved word")
        if name != skill_dir.name:
            errors.append(
                f"'name' {name!r} does not match the directory name {skill_dir.name!r}"
            )

    description = frontmatter.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("'description' is missing or empty")
    else:
        if len(description) > DESCRIPTION_MAX:
            errors.append(
                f"'description' has {len(description)} characters; "
                f"the limit is {DESCRIPTION_MAX}"
            )
        if XML_TAG_PATTERN.search(description):
            errors.append("'description' must not contain XML tags")

    if errors:
        fail(f"{skill_md} failed validation:\n  - " + "\n  - ".join(errors))

    print(f"validated {skill_md}: name={name!r}, description={len(description)} characters")
    return name


def is_excluded(relative: Path) -> bool:
    for part in relative.parts:
        if part in EXCLUDED_NAMES or part.startswith(EXCLUDED_PREFIXES):
            return True
    return relative.name.endswith(EXCLUDED_SUFFIXES)


def collect_files(skill_dir: Path) -> list[Path]:
    files = []
    for path in skill_dir.rglob("*"):
        relative = path.relative_to(skill_dir)
        if path.is_symlink():
            fail(f"{path} is a symbolic link; skill archives must contain regular files")
        if path.is_file() and not is_excluded(relative):
            files.append(relative)
    # Sort by the POSIX path string so the order does not depend on the filesystem.
    return sorted(files, key=lambda p: p.as_posix())


def build_archive(skill_dir: Path, name: str, archive: Path) -> None:
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for relative in collect_files(skill_dir):
            info = zipfile.ZipInfo(f"{name}/{relative.as_posix()}", FIXED_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix, so external_attr carries permissions
            info.external_attr = FILE_MODE << 16
            zf.writestr(info, (skill_dir / relative).read_bytes())


def main() -> None:
    if len(sys.argv) != 3:
        print("usage: scripts/package-skill.py <skill-dir> <output-dir>", file=sys.stderr)
        sys.exit(2)
    skill_dir = Path(sys.argv[1]).resolve()
    output_dir = Path(sys.argv[2]).resolve()
    if not skill_dir.is_dir():
        fail(f"{skill_dir} is not a directory")

    name = validate(skill_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    zip_path = output_dir / f"{name}.zip"
    skill_path = output_dir / f"{name}.skill"
    build_archive(skill_dir, name, zip_path)
    shutil.copyfile(zip_path, skill_path)

    for path in (zip_path, skill_path):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"wrote {path} (sha256 {digest})")


if __name__ == "__main__":
    main()
