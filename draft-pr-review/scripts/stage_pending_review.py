#!/usr/bin/env python3
"""Validate and stage an unsubmitted GitHub pull-request review."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


HUNK_RE = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
ALLOWED_COMMENT_KEYS = {
    "path",
    "line",
    "side",
    "body",
    "start_line",
    "start_side",
}


class StageError(RuntimeError):
    """A safe, user-actionable staging failure."""


def run_command(command: list[str], *, stdin: str | None = None) -> str:
    result = subprocess.run(
        command,
        input=stdin,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "command failed"
        raise StageError(f"{' '.join(command[:3])}: {detail}")
    return result.stdout


def run_gh_json(arguments: list[str], *, stdin: str | None = None) -> Any:
    output = run_command(["gh", *arguments], stdin=stdin)
    try:
        return json.loads(output)
    except json.JSONDecodeError as error:
        raise StageError("GitHub CLI returned invalid JSON") from error


def paginated_items(endpoint: str) -> list[dict[str, Any]]:
    pages = run_gh_json(["api", "--paginate", "--slurp", endpoint])
    if not isinstance(pages, list):
        raise StageError(f"Expected paginated JSON from {endpoint}")

    items: list[dict[str, Any]] = []
    for page in pages:
        if not isinstance(page, list):
            raise StageError(f"Expected an array page from {endpoint}")
        for item in page:
            if not isinstance(item, dict):
                raise StageError(f"Expected objects from {endpoint}")
            items.append(item)
    return items


def resolve_repo(explicit_repo: str | None) -> str:
    if explicit_repo:
        return explicit_repo
    return run_command(
        ["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"]
    ).strip()


def resolve_pr(explicit_pr: int | None) -> int:
    if explicit_pr is not None:
        return explicit_pr
    value = run_command(
        ["gh", "pr", "view", "--json", "number", "--jq", ".number"]
    ).strip()
    try:
        return int(value)
    except ValueError as error:
        raise StageError("Could not resolve the current pull request number") from error


def load_review_input(path: Path) -> tuple[str, list[dict[str, Any]]]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise StageError(f"Could not read {path}: {error}") from error
    except json.JSONDecodeError as error:
        raise StageError(f"Invalid JSON in {path}: {error}") from error

    if not isinstance(document, dict):
        raise StageError("Input must be a JSON object")

    reviewed_head = document.get("reviewed_head")
    comments = document.get("comments")
    if not isinstance(reviewed_head, str) or not reviewed_head.strip():
        raise StageError("Input requires a non-empty reviewed_head")
    if not isinstance(comments, list):
        raise StageError("Input requires a comments array")
    if not all(isinstance(comment, dict) for comment in comments):
        raise StageError("Every comment must be a JSON object")

    typed_comments = [dict(comment) for comment in comments]
    validate_comment_shapes(typed_comments)
    return reviewed_head, typed_comments


def require_positive_int(value: Any, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise StageError(f"{label} must be a positive integer")
    return value


def validate_comment_shapes(comments: list[dict[str, Any]]) -> None:
    for index, comment in enumerate(comments, start=1):
        unknown = set(comment) - ALLOWED_COMMENT_KEYS
        if unknown:
            names = ", ".join(sorted(unknown))
            raise StageError(f"Comment {index} has unsupported keys: {names}")

        path = comment.get("path")
        body = comment.get("body")
        side = comment.get("side")
        if not isinstance(path, str) or not path.strip():
            raise StageError(f"Comment {index} requires a non-empty path")
        if path.startswith("/"):
            raise StageError(f"Comment {index} path must be relative to the repository")
        if not isinstance(body, str) or not body.strip():
            raise StageError(f"Comment {index} requires a non-empty body")
        if side not in {"LEFT", "RIGHT"}:
            raise StageError(f"Comment {index} side must be LEFT or RIGHT")
        line = require_positive_int(comment.get("line"), f"Comment {index} line")

        has_start_line = "start_line" in comment
        has_start_side = "start_side" in comment
        if has_start_line != has_start_side:
            raise StageError(
                f"Comment {index} must provide start_line and start_side together"
            )
        if has_start_line:
            start_line = require_positive_int(
                comment["start_line"], f"Comment {index} start_line"
            )
            if comment["start_side"] not in {"LEFT", "RIGHT"}:
                raise StageError(f"Comment {index} start_side must be LEFT or RIGHT")
            if start_line >= line:
                raise StageError(f"Comment {index} start_line must be less than line")


def patch_anchors(patch: str) -> dict[str, set[int]]:
    anchors = {"LEFT": set(), "RIGHT": set()}
    old_line = 0
    new_line = 0
    in_hunk = False

    for raw_line in patch.splitlines():
        match = HUNK_RE.match(raw_line)
        if match:
            old_line = int(match.group(1))
            new_line = int(match.group(2))
            in_hunk = True
            continue
        if not in_hunk or raw_line.startswith("\\"):
            continue

        prefix = raw_line[:1]
        if prefix == " ":
            anchors["LEFT"].add(old_line)
            anchors["RIGHT"].add(new_line)
            old_line += 1
            new_line += 1
        elif prefix == "-":
            anchors["LEFT"].add(old_line)
            old_line += 1
        elif prefix == "+":
            anchors["RIGHT"].add(new_line)
            new_line += 1

    return anchors


def collect_file_anchors(repo: str, pr: int) -> dict[str, dict[str, set[int]]]:
    files = paginated_items(f"repos/{repo}/pulls/{pr}/files?per_page=100")
    anchors: dict[str, dict[str, set[int]]] = {}
    for file_info in files:
        filename = file_info.get("filename")
        patch = file_info.get("patch")
        if isinstance(filename, str) and isinstance(patch, str):
            anchors[filename] = patch_anchors(patch)
    return anchors


def validate_comment_anchors(
    comments: list[dict[str, Any]], anchors: dict[str, dict[str, set[int]]]
) -> None:
    for index, comment in enumerate(comments, start=1):
        path = comment["path"]
        file_anchors = anchors.get(path)
        if file_anchors is None:
            raise StageError(
                f"Comment {index}: {path} has no textual patch in the PR; "
                "use the current PR path and a visible diff line"
            )

        targets = [(comment["side"], comment["line"], "line")]
        if "start_line" in comment:
            targets.append((comment["start_side"], comment["start_line"], "start_line"))
        for side, line, label in targets:
            if line not in file_anchors[side]:
                raise StageError(
                    f"Comment {index}: {path} {label} {line} is not visible "
                    f"on the {side} side of the PR diff"
                )


def find_pending_review(repo: str, pr: int, login: str) -> dict[str, Any] | None:
    reviews = paginated_items(f"repos/{repo}/pulls/{pr}/reviews?per_page=100")
    for review in reviews:
        user = review.get("user")
        if (
            review.get("state") == "PENDING"
            and isinstance(user, dict)
            and user.get("login") == login
        ):
            return review
    return None


def stage_review(
    repo: str,
    pr: int,
    reviewed_head: str,
    comments: list[dict[str, Any]],
    *,
    dry_run: bool,
) -> dict[str, Any]:
    if not comments:
        return {"state": "NO_FINDINGS", "staged": False, "comment_count": 0}

    pull = run_gh_json(["api", f"repos/{repo}/pulls/{pr}"])
    if not isinstance(pull, dict):
        raise StageError("GitHub returned an invalid pull request response")
    head = pull.get("head")
    current_head = head.get("sha") if isinstance(head, dict) else None
    if current_head != reviewed_head:
        raise StageError(
            f"PR head changed: reviewed {reviewed_head}, current {current_head}. "
            "Re-verify the findings before staging."
        )

    viewer = run_gh_json(["api", "user"])
    login = viewer.get("login") if isinstance(viewer, dict) else None
    if not isinstance(login, str):
        raise StageError("Could not resolve the authenticated GitHub user")

    pending = find_pending_review(repo, pr, login)
    if pending is not None:
        url = pending.get("html_url") or f"review id {pending.get('id')}"
        raise StageError(f"A pending review already exists: {url}")

    anchors = collect_file_anchors(repo, pr)
    validate_comment_anchors(comments, anchors)

    payload = {"commit_id": current_head, "comments": comments}
    if dry_run:
        return {
            "state": "VALIDATED",
            "staged": False,
            "comment_count": len(comments),
            "commit_id": current_head,
        }

    review = run_gh_json(
        [
            "api",
            "-X",
            "POST",
            f"repos/{repo}/pulls/{pr}/reviews",
            "--input",
            "-",
        ],
        stdin=json.dumps(payload),
    )
    if not isinstance(review, dict) or review.get("state") != "PENDING":
        state = review.get("state") if isinstance(review, dict) else None
        raise StageError(f"GitHub created an unexpected review state: {state}")

    return {
        "state": "PENDING",
        "staged": True,
        "comment_count": len(comments),
        "commit_id": current_head,
        "review_id": review.get("id"),
        "html_url": review.get("html_url"),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate and stage a PENDING GitHub pull-request review."
    )
    parser.add_argument("--repo", help="Repository in OWNER/REPO form")
    parser.add_argument("--pr", type=int, help="Pull request number")
    parser.add_argument("--input", required=True, type=Path, help="Review JSON file")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run all read-only checks without creating a review",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        reviewed_head, comments = load_review_input(args.input)
        if not comments:
            result = {
                "state": "NO_FINDINGS",
                "staged": False,
                "comment_count": 0,
            }
        else:
            repo = resolve_repo(args.repo)
            pr = resolve_pr(args.pr)
            result = stage_review(
                repo,
                pr,
                reviewed_head,
                comments,
                dry_run=args.dry_run,
            )
    except StageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
