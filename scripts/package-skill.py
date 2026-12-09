#!/usr/bin/env python3
"""Validate a skill directory and package it as an uploadable archive.

Usage:
    scripts/package-skill.py <skill-dir> <output-dir>
        [--version VERSION] [--author NAME] [--repository URL]

The script checks the SKILL.md frontmatter against the Agent Skills
specification (https://agentskills.io/specification) and the Claude
requirements (https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).
It then writes three ZIP archives to <output-dir>:

    <name>.zip         the skill archive, for claude.ai, Claude Desktop, and the APIs
    <name>.skill       a byte-identical copy with the extension that Anthropic's
                       skill-creator produces
    <name>-plugin.zip  a plugin archive for ChatGPT and Codex

The skill archives contain the skill directory as their single top-level
entry, so SKILL.md sits at <name>/SKILL.md. The plugin archive wraps the same
files in the Codex plugin layout: a manifest at .codex-plugin/plugin.json and
the skill at skills/<name>/SKILL.md. ChatGPT's plugin upload rejects an
archive without one of these. The --version, --author, and --repository
options fill in the manifest.

Every archive is reproducible: files are added in sorted order with a fixed
timestamp and fixed permissions, so the same input always produces the same
bytes.

The script requires PyYAML.
"""

from __future__ import annotations

import argparse
import hashlib
import json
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


def validate(skill_dir: Path) -> dict:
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
    return frontmatter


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


def write_entry(zf: zipfile.ZipFile, archive_path: str, data: bytes) -> None:
    info = zipfile.ZipInfo(archive_path, FIXED_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3  # Unix, so external_attr carries permissions
    info.external_attr = FILE_MODE << 16
    zf.writestr(info, data)


def build_archive(skill_dir: Path, prefix: str, archive: Path, extra: dict | None = None) -> None:
    """Write the skill's files under <prefix>/, plus any extra entries."""
    entries = {
        f"{prefix}/{relative.as_posix()}": (skill_dir / relative).read_bytes()
        for relative in collect_files(skill_dir)
    }
    entries.update(extra or {})
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for archive_path in sorted(entries):
            write_entry(zf, archive_path, entries[archive_path])


def plugin_manifest(frontmatter: dict, version: str, author: str, repository: str | None) -> bytes:
    """Build a Codex plugin manifest (.codex-plugin/plugin.json) for one skill."""
    name = frontmatter["name"]
    description = " ".join(frontmatter["description"].split())
    # The interface needs a short description; the first sentence of the
    # skill's description is the closest existing summary.
    short_description = description.split(". ")[0].rstrip(".")
    manifest = {
        "name": name,
        "version": version,
        "description": description,
        "author": {"name": author},
        "skills": "./skills/",
        "interface": {
            "displayName": name.replace("-", " ").title(),
            "shortDescription": short_description,
            "developerName": author,
            "category": "Productivity",
        },
    }
    if isinstance(frontmatter.get("license"), str):
        manifest["license"] = frontmatter["license"]
    if repository:
        manifest["repository"] = repository
        manifest["homepage"] = repository
    return (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and package a skill directory.")
    parser.add_argument("skill_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--version", default="0.0.0", help="plugin manifest version (semver)")
    parser.add_argument("--author", default="Unknown", help="plugin manifest author name")
    parser.add_argument("--repository", help="plugin manifest repository and homepage URL")
    args = parser.parse_args()

    skill_dir = args.skill_dir.resolve()
    output_dir = args.output_dir.resolve()
    if not skill_dir.is_dir():
        fail(f"{skill_dir} is not a directory")

    frontmatter = validate(skill_dir)
    name = frontmatter["name"]
    output_dir.mkdir(parents=True, exist_ok=True)

    zip_path = output_dir / f"{name}.zip"
    skill_path = output_dir / f"{name}.skill"
    plugin_path = output_dir / f"{name}-plugin.zip"
    build_archive(skill_dir, name, zip_path)
    shutil.copyfile(zip_path, skill_path)
    build_archive(
        skill_dir,
        f"skills/{name}",
        plugin_path,
        extra={
            ".codex-plugin/plugin.json": plugin_manifest(
                frontmatter, args.version, args.author, args.repository
            )
        },
    )

    for path in (zip_path, skill_path, plugin_path):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"wrote {path} (sha256 {digest})")


if __name__ == "__main__":
    main()
