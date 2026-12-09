#!/usr/bin/env python3
"""Validate a PR explainer graph and build one self-contained HTML page.

Usage:
  python3 build.py GRAPH.json OUT.html
  python3 build.py GRAPH.json --check
  python3 build.py GRAPH.json OUT.html --audit [--browser PATH]

Warnings go to stderr. "defect:" lines must be fixed. "budget:" lines are fixed
by cutting, or kept only when the result states why.

Exit codes: 0 success (with --audit, the layout audit passed), 1 input,
validation, or output error, 2 usage error, 3 the audit found layout problems,
4 the audit did not run (no browser, or the headless run failed or timed out).
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any
from urllib.parse import quote

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "explainer.html"
GRAPH_PLACEHOLDER = '<script id="graph" type="application/json">{}</script>'
DESCRIPTION_PLACEHOLDER = '<meta name="description" content="">'
FAVICON_PLACEHOLDER = "<!-- favicon -->"
TITLE_PLACEHOLDER = "<title>PR Explainer</title>"

SCHEMA_VERSION = "0.4.0"
# Approximate character counts that fit the node boxes in the template:
# 188 pixels wide in architecture views, 160 pixels wide in data-flow views.
FIT_LIMITS = {"node label": 22, "node subtitle": 28, "edge label": 24}
FLOW_FIT_LIMITS = {"node label": 20, "node subtitle": 25}
# Upper targets from "Budget the graph first" in SKILL.md. A graph above one
# gets a budget warning; the LIMITS table below stays the hard ceiling.
BUDGET_TARGETS = {
    "nodes in a view": 9,
    "views": 4,
    "lanes": 5,
    "walkthrough steps": 7,
}
EXIT_PROBLEMS = 3
EXIT_AUDIT_NOT_RUN = 4
BROWSER_ENV = "PR_EXPLAINER_BROWSER"
AUDIT_TIMEOUT_SECONDS = 60
AUDIT_RESULT_ID = "pr-explainer-audit-result"
DELTA_VALUES = {"added", "modified", "removed", "unchanged"}
NODE_KINDS = {
    "service",
    "app",
    "module",
    "function",
    "route",
    "job",
    "queue",
    "datastore",
    "cache",
    "external",
    "ui",
    "config",
    "test",
    "package",
    "other",
}
EDGE_KINDS = {
    "call",
    "http",
    "rpc",
    "event",
    "queue",
    "data",
    "dependency",
    "render",
    "other",
}
MESSAGE_KINDS = {"sync", "async", "return", "self"}
EMPHASIS_VALUES = {"normal", "hero", "muted"}
CHIP_TONES = {"neutral", "added", "modified", "removed", "hero"}
REVISION_VALUES = {"base", "head"}
LENS_VALUES = {"architecture", "data_flow"}
JS_SAFE_INTEGER = 9_007_199_254_740_991

ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}\Z")
SHA_PATTERN = re.compile(r"[0-9a-f]{7,40}\Z")
DASH_PATTERN = re.compile("[—–]")
INLINE_CODE_PATTERN = re.compile(r"`[^`]*`")

LIMITS = {
    "lanes": (1, 12),
    "nodes": (1, 96),
    "edges": (0, 192),
    "flows": (0, 8),
    "participants": (2, 12),
    "messages": (1, 64),
    "views": (1, 16),
    "walkthrough_steps": (2, 9),
    "stats_chips": (1, 8),
    "badges": (0, 6),
}


def as_object(value: object, path: str, errors: list[str]) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        errors.append(f"{path}: must be an object")
        return None
    return value


def as_list(value: object, path: str, errors: list[str]) -> list[Any] | None:
    if not isinstance(value, list):
        errors.append(f"{path}: must be an array")
        return None
    return value


def as_string(
    value: object,
    path: str,
    errors: list[str],
    *,
    required: bool = False,
) -> str | None:
    if not isinstance(value, str):
        errors.append(f"{path}: must be a string")
        return None
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        errors.append(f"{path}: must contain valid Unicode scalar values")
        return None
    if required and not value.strip():
        errors.append(f"{path}: must not be empty")
        return None
    return value


def optional_string(
    value: dict[str, Any], key: str, path: str, errors: list[str]
) -> str | None:
    if key not in value:
        return None
    return as_string(value[key], f"{path}.{key}", errors)


def reject_unknown(
    value: dict[str, Any], allowed: set[str], path: str, errors: list[str]
) -> None:
    for key in sorted(value, key=repr):
        if not isinstance(key, str):
            errors.append(f"{path}: object keys must be strings")
            continue
        try:
            key.encode("utf-8")
        except UnicodeEncodeError:
            errors.append(
                f"{path}: object keys must contain valid Unicode scalar values"
            )
            continue
        if key not in allowed:
            errors.append(f"{path}.{key}: unknown field")


def check_prose(value: object, path: str, errors: list[str]) -> None:
    if isinstance(value, str) and DASH_PATTERN.search(
        INLINE_CODE_PATTERN.sub("", value)
    ):
        errors.append(f"{path}: use a hyphen instead of an em or en dash")


def check_length(
    value: str | None,
    path: str,
    errors: list[str],
    *,
    maximum: int,
) -> None:
    if value is not None and len(value) > maximum:
        errors.append(f"{path}: must contain at most {maximum} characters")


def check_id(value: object, path: str, errors: list[str]) -> str | None:
    item_id = as_string(value, path, errors, required=True)
    if item_id is not None and not ID_PATTERN.fullmatch(item_id):
        errors.append(
            f"{path}: use 1-128 portable characters: letters, digits, . _ : / -"
        )
        return None
    return item_id


def check_enum(
    value: object,
    choices: set[str],
    path: str,
    errors: list[str],
) -> str | None:
    text = as_string(value, path, errors, required=True)
    if text is not None and text not in choices:
        errors.append(f"{path}: expected one of {', '.join(sorted(choices))}")
        return None
    return text


def check_bool(value: object, path: str, errors: list[str]) -> bool | None:
    if not isinstance(value, bool):
        errors.append(f"{path}: must be true or false")
        return None
    return value


def check_positive_int(
    value: object,
    path: str,
    errors: list[str],
    *,
    minimum: int = 1,
    maximum: int | None = None,
) -> int | None:
    if not isinstance(value, int) or isinstance(value, bool):
        errors.append(f"{path}: must be an integer")
        return None
    if value < minimum:
        errors.append(f"{path}: must be at least {minimum}")
        return None
    if maximum is not None and value > maximum:
        errors.append(f"{path}: must be at most {maximum}")
        return None
    return value


def check_nonnegative_int(
    value: object,
    path: str,
    errors: list[str],
    *,
    maximum: int | None = None,
) -> int | None:
    return check_positive_int(value, path, errors, minimum=0, maximum=maximum)


def check_count(
    items: list[Any],
    path: str,
    errors: list[str],
    limits_key: str,
) -> None:
    minimum, maximum = LIMITS[limits_key]
    if not minimum <= len(items) <= maximum:
        errors.append(f"{path}: must contain between {minimum} and {maximum} items")


def check_unique(values: list[str], path: str, errors: list[str]) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            errors.append(f"{path}: duplicate value {value!r}")
        seen.add(value)


def validate_file_ref(
    raw: object, path: str, errors: list[str]
) -> dict[str, Any] | None:
    ref = as_object(raw, path, errors)
    if ref is None:
        return None
    reject_unknown(ref, {"path", "start_line", "end_line", "revision"}, path, errors)

    raw_path = as_string(ref.get("path"), f"{path}.path", errors, required=True)
    if raw_path is not None:
        check_length(raw_path, f"{path}.path", errors, maximum=240)
        parts = pathlib.PurePosixPath(raw_path).parts
        if (
            raw_path.startswith("/")
            or "\\" in raw_path
            or any(
                ord(character) < 32 or ord(character) == 127 for character in raw_path
            )
            or not parts
            or any(part in {"", ".", ".."} for part in parts)
            or "://" in raw_path
        ):
            errors.append(f"{path}.path: use a safe repository-relative POSIX path")

    start = check_positive_int(
        ref.get("start_line"),
        f"{path}.start_line",
        errors,
        maximum=JS_SAFE_INTEGER,
    )
    end: int | None = None
    if "end_line" in ref:
        end = check_positive_int(
            ref["end_line"],
            f"{path}.end_line",
            errors,
            maximum=JS_SAFE_INTEGER,
        )
    if start is not None and end is not None and end < start:
        errors.append(f"{path}.end_line: must be greater than or equal to start_line")

    check_enum(ref.get("revision"), REVISION_VALUES, f"{path}.revision", errors)
    return ref


def validate_files(
    raw: object,
    path: str,
    errors: list[str],
    *,
    delta: str | None = None,
    required: bool = False,
) -> list[dict[str, Any]]:
    files = as_list(raw, path, errors)
    if files is None:
        return []
    if len(files) > 20:
        errors.append(f"{path}: must contain at most 20 file references")

    valid: list[dict[str, Any]] = []
    for index, raw_ref in enumerate(files):
        ref = validate_file_ref(raw_ref, f"{path}[{index}]", errors)
        if ref is not None:
            valid.append(ref)

    if required and not files:
        errors.append(f"{path}: must contain at least one source reference")
    if delta in {"added", "modified", "removed"} and not files:
        errors.append(f"{path}: changed elements require source evidence")

    revisions = {
        ref.get("revision")
        for ref in valid
        if isinstance(ref.get("revision"), str)
        and ref.get("revision") in REVISION_VALUES
    }
    if delta == "added" and revisions and revisions != {"head"}:
        errors.append(f"{path}: added elements may reference only the head revision")
    if delta == "removed" and revisions and revisions != {"base"}:
        errors.append(f"{path}: removed elements may reference only the base revision")
    if delta == "modified" and files and "head" not in revisions:
        errors.append(f"{path}: modified elements require a head revision reference")
    return valid


def validate_provenance(raw: object, path: str, errors: list[str]) -> None:
    value = as_object(raw, path, errors)
    if value is None:
        return
    reject_unknown(value, {"repository", "base", "head", "inspected_on"}, path, errors)

    repository = optional_string(value, "repository", path, errors)
    if repository is not None:
        if not repository.strip():
            errors.append(f"{path}.repository: must not be empty")
        check_length(repository, f"{path}.repository", errors, maximum=160)

    base = as_string(value.get("base"), f"{path}.base", errors, required=True)
    head = as_string(value.get("head"), f"{path}.head", errors, required=True)
    for name, revision in (("base", base), ("head", head)):
        if revision is not None and not SHA_PATTERN.fullmatch(revision):
            errors.append(
                f"{path}.{name}: use a lowercase Git SHA with 7-40 characters"
            )
    if base is not None and head is not None and base == head:
        errors.append(f"{path}: base and head must differ")

    inspected = as_string(
        value.get("inspected_on"), f"{path}.inspected_on", errors, required=True
    )
    if inspected is not None:
        try:
            parsed = dt.date.fromisoformat(inspected)
        except ValueError:
            errors.append(f"{path}.inspected_on: use YYYY-MM-DD")
        else:
            if parsed.isoformat() != inspected:
                errors.append(f"{path}.inspected_on: use YYYY-MM-DD")


def validate_stats(raw: object, path: str, errors: list[str]) -> None:
    value = as_object(raw, path, errors)
    if value is None:
        return
    reject_unknown(value, {"chips"}, path, errors)
    chips = as_list(value.get("chips"), f"{path}.chips", errors)
    if chips is None:
        return
    check_count(chips, f"{path}.chips", errors, "stats_chips")
    for index, raw_chip in enumerate(chips):
        chip_path = f"{path}.chips[{index}]"
        chip = as_object(raw_chip, chip_path, errors)
        if chip is None:
            continue
        reject_unknown(chip, {"label", "value", "tone"}, chip_path, errors)
        label = as_string(
            chip.get("label"), f"{chip_path}.label", errors, required=True
        )
        chip_value = as_string(
            chip.get("value"), f"{chip_path}.value", errors, required=True
        )
        check_length(label, f"{chip_path}.label", errors, maximum=28)
        check_length(chip_value, f"{chip_path}.value", errors, maximum=24)
        check_enum(chip.get("tone"), CHIP_TONES, f"{chip_path}.tone", errors)
        check_prose(label, f"{chip_path}.label", errors)
        check_prose(chip_value, f"{chip_path}.value", errors)


def validate_lanes(raw: object, path: str, errors: list[str]) -> set[str]:
    values = as_list(raw, path, errors)
    if values is None:
        return set()
    check_count(values, path, errors, "lanes")
    lane_ids: list[str] = []
    for index, raw_lane in enumerate(values):
        lane_path = f"{path}[{index}]"
        lane = as_object(raw_lane, lane_path, errors)
        if lane is None:
            continue
        reject_unknown(lane, {"id", "label", "subtitle"}, lane_path, errors)
        lane_id = check_id(lane.get("id"), f"{lane_path}.id", errors)
        if lane_id is not None:
            lane_ids.append(lane_id)
        label = as_string(
            lane.get("label"), f"{lane_path}.label", errors, required=True
        )
        subtitle = optional_string(lane, "subtitle", lane_path, errors)
        check_length(label, f"{lane_path}.label", errors, maximum=32)
        check_length(subtitle, f"{lane_path}.subtitle", errors, maximum=64)
        check_prose(label, f"{lane_path}.label", errors)
        check_prose(subtitle, f"{lane_path}.subtitle", errors)
    check_unique(lane_ids, f"{path}.id", errors)
    return set(lane_ids)


def validate_badges(raw: object, path: str, errors: list[str]) -> None:
    values = as_list(raw, path, errors)
    if values is None:
        return
    check_count(values, path, errors, "badges")
    badges: list[str] = []
    for index, raw_badge in enumerate(values):
        badge = as_string(raw_badge, f"{path}[{index}]", errors, required=True)
        if badge is not None:
            check_length(badge, f"{path}[{index}]", errors, maximum=24)
            check_prose(badge, f"{path}[{index}]", errors)
            badges.append(badge)
    check_unique(badges, path, errors)


def validate_nodes(
    raw: object, path: str, lane_ids: set[str], errors: list[str]
) -> tuple[set[str], list[dict[str, Any]]]:
    values = as_list(raw, path, errors)
    if values is None:
        return set(), []
    check_count(values, path, errors, "nodes")
    node_ids: list[str] = []
    valid: list[dict[str, Any]] = []
    for index, raw_node in enumerate(values):
        node_path = f"{path}[{index}]"
        node = as_object(raw_node, node_path, errors)
        if node is None:
            continue
        valid.append(node)
        reject_unknown(
            node,
            {
                "id",
                "label",
                "subtitle",
                "kind",
                "delta",
                "lane",
                "summary",
                "files",
                "badges",
            },
            node_path,
            errors,
        )
        node_id = check_id(node.get("id"), f"{node_path}.id", errors)
        if node_id is not None:
            node_ids.append(node_id)
        label = as_string(
            node.get("label"), f"{node_path}.label", errors, required=True
        )
        subtitle = optional_string(node, "subtitle", node_path, errors)
        summary = optional_string(node, "summary", node_path, errors)
        check_length(label, f"{node_path}.label", errors, maximum=52)
        check_length(subtitle, f"{node_path}.subtitle", errors, maximum=72)
        check_length(summary, f"{node_path}.summary", errors, maximum=320)
        check_prose(label, f"{node_path}.label", errors)
        check_prose(subtitle, f"{node_path}.subtitle", errors)
        check_prose(summary, f"{node_path}.summary", errors)
        check_enum(node.get("kind"), NODE_KINDS, f"{node_path}.kind", errors)
        delta = check_enum(
            node.get("delta"), DELTA_VALUES, f"{node_path}.delta", errors
        )
        lane = as_string(node.get("lane"), f"{node_path}.lane", errors, required=True)
        if lane is not None and lane not in lane_ids:
            errors.append(f"{node_path}.lane: unknown lane {lane!r}")
        validate_files(node.get("files"), f"{node_path}.files", errors, delta=delta)
        if "badges" in node:
            validate_badges(node["badges"], f"{node_path}.badges", errors)
    check_unique(node_ids, f"{path}.id", errors)
    return set(node_ids), valid


def validate_edges(
    raw: object, path: str, node_ids: set[str], errors: list[str]
) -> tuple[set[str], list[dict[str, Any]]]:
    values = as_list(raw, path, errors)
    if values is None:
        return set(), []
    check_count(values, path, errors, "edges")
    edge_ids: list[str] = []
    valid: list[dict[str, Any]] = []
    hero_count = 0
    for index, raw_edge in enumerate(values):
        edge_path = f"{path}[{index}]"
        edge = as_object(raw_edge, edge_path, errors)
        if edge is None:
            continue
        valid.append(edge)
        reject_unknown(
            edge,
            {
                "id",
                "from",
                "to",
                "label",
                "kind",
                "delta",
                "emphasis",
                "animated",
                "summary",
                "files",
            },
            edge_path,
            errors,
        )
        edge_id = check_id(edge.get("id"), f"{edge_path}.id", errors)
        if edge_id is not None:
            edge_ids.append(edge_id)
        for key in ("from", "to"):
            endpoint = as_string(
                edge.get(key), f"{edge_path}.{key}", errors, required=True
            )
            if endpoint is not None and endpoint not in node_ids:
                errors.append(f"{edge_path}.{key}: unknown node {endpoint!r}")
        label = optional_string(edge, "label", edge_path, errors)
        check_length(label, f"{edge_path}.label", errors, maximum=64)
        check_prose(label, f"{edge_path}.label", errors)
        edge_summary = optional_string(edge, "summary", edge_path, errors)
        check_length(edge_summary, f"{edge_path}.summary", errors, maximum=320)
        check_prose(edge_summary, f"{edge_path}.summary", errors)
        check_enum(edge.get("kind"), EDGE_KINDS, f"{edge_path}.kind", errors)
        delta = check_enum(
            edge.get("delta"), DELTA_VALUES, f"{edge_path}.delta", errors
        )
        if "emphasis" in edge:
            emphasis = check_enum(
                edge["emphasis"], EMPHASIS_VALUES, f"{edge_path}.emphasis", errors
            )
            if emphasis == "hero":
                hero_count += 1
        if "animated" in edge:
            check_bool(edge["animated"], f"{edge_path}.animated", errors)
        validate_files(edge.get("files"), f"{edge_path}.files", errors, delta=delta)
    check_unique(edge_ids, f"{path}.id", errors)
    if hero_count > 2:
        errors.append(f"{path}: no more than two edges may use hero emphasis")
    return set(edge_ids), valid


def validate_string_id_list(
    raw: object,
    path: str,
    errors: list[str],
    *,
    known: set[str] | None = None,
    limits_key: str | None = None,
    require_nonempty: bool = False,
) -> list[str]:
    values = as_list(raw, path, errors)
    if values is None:
        return []
    if limits_key is not None:
        check_count(values, path, errors, limits_key)
    elif require_nonempty and not values:
        errors.append(f"{path}: must contain at least one item")
    ids: list[str] = []
    for index, raw_value in enumerate(values):
        item_id = check_id(raw_value, f"{path}[{index}]", errors)
        if item_id is not None:
            ids.append(item_id)
            if known is not None and item_id not in known:
                errors.append(f"{path}[{index}]: unknown id {item_id!r}")
    check_unique(ids, path, errors)
    return ids


def validate_flows(
    raw: object, path: str, node_ids: set[str], errors: list[str]
) -> tuple[set[str], dict[str, set[str]], list[dict[str, Any]]]:
    values = as_list(raw, path, errors)
    if values is None:
        return set(), {}, []
    check_count(values, path, errors, "flows")
    flow_ids: list[str] = []
    message_ids_by_flow: dict[str, set[str]] = {}
    valid: list[dict[str, Any]] = []
    for index, raw_flow in enumerate(values):
        flow_path = f"{path}[{index}]"
        flow = as_object(raw_flow, flow_path, errors)
        if flow is None:
            continue
        valid.append(flow)
        reject_unknown(
            flow,
            {"id", "title", "delta", "participants", "messages"},
            flow_path,
            errors,
        )
        flow_id = check_id(flow.get("id"), f"{flow_path}.id", errors)
        if flow_id is not None:
            flow_ids.append(flow_id)
        title = as_string(
            flow.get("title"), f"{flow_path}.title", errors, required=True
        )
        check_length(title, f"{flow_path}.title", errors, maximum=80)
        check_prose(title, f"{flow_path}.title", errors)
        check_enum(flow.get("delta"), DELTA_VALUES, f"{flow_path}.delta", errors)
        participants = validate_string_id_list(
            flow.get("participants"),
            f"{flow_path}.participants",
            errors,
            known=node_ids,
            limits_key="participants",
        )
        participant_ids = set(participants)

        messages = as_list(flow.get("messages"), f"{flow_path}.messages", errors)
        message_ids: list[str] = []
        if messages is not None:
            check_count(messages, f"{flow_path}.messages", errors, "messages")
            for message_index, raw_message in enumerate(messages):
                message_path = f"{flow_path}.messages[{message_index}]"
                message = as_object(raw_message, message_path, errors)
                if message is None:
                    continue
                reject_unknown(
                    message,
                    {
                        "id",
                        "from",
                        "to",
                        "label",
                        "kind",
                        "delta",
                        "repeat",
                        "summary",
                        "files",
                    },
                    message_path,
                    errors,
                )
                message_id = check_id(message.get("id"), f"{message_path}.id", errors)
                if message_id is not None:
                    message_ids.append(message_id)
                endpoints: dict[str, str | None] = {}
                for key in ("from", "to"):
                    endpoint = as_string(
                        message.get(key), f"{message_path}.{key}", errors, required=True
                    )
                    endpoints[key] = endpoint
                    if endpoint is not None and endpoint not in participant_ids:
                        errors.append(
                            f"{message_path}.{key}: node {endpoint!r} is not a flow participant"
                        )
                label = as_string(
                    message.get("label"), f"{message_path}.label", errors, required=True
                )
                summary = optional_string(message, "summary", message_path, errors)
                check_length(label, f"{message_path}.label", errors, maximum=72)
                check_length(summary, f"{message_path}.summary", errors, maximum=240)
                check_prose(label, f"{message_path}.label", errors)
                check_prose(summary, f"{message_path}.summary", errors)
                kind = check_enum(
                    message.get("kind"), MESSAGE_KINDS, f"{message_path}.kind", errors
                )
                if (
                    endpoints.get("from") is not None
                    and endpoints.get("to") is not None
                ):
                    is_self = endpoints["from"] == endpoints["to"]
                    if kind == "self" and not is_self:
                        errors.append(
                            f"{message_path}: self messages must use one participant"
                        )
                    if kind is not None and kind != "self" and is_self:
                        errors.append(
                            f"{message_path}: same-participant messages must use kind 'self'"
                        )
                delta = check_enum(
                    message.get("delta"), DELTA_VALUES, f"{message_path}.delta", errors
                )
                if "repeat" in message:
                    check_positive_int(
                        message["repeat"],
                        f"{message_path}.repeat",
                        errors,
                        minimum=2,
                        maximum=99,
                    )
                validate_files(
                    message.get("files"), f"{message_path}.files", errors, delta=delta
                )
        check_unique(message_ids, f"{flow_path}.messages.id", errors)
        if flow_id is not None:
            message_ids_by_flow[flow_id] = set(message_ids)
    check_unique(flow_ids, f"{path}.id", errors)
    return set(flow_ids), message_ids_by_flow, valid


def architecture_scope(
    raw: object,
    path: str,
    node_ids: set[str],
    edge_ids: set[str],
    errors: list[str],
) -> tuple[set[str] | None, set[str] | None]:
    scope = as_object(raw, path, errors)
    if scope is None:
        return set(), set()
    reject_unknown(scope, {"kind", "nodes", "edges"}, path, errors)
    kind = check_enum(scope.get("kind"), {"all", "selection"}, f"{path}.kind", errors)
    if kind == "all":
        if "nodes" in scope or "edges" in scope:
            errors.append(f"{path}: an all scope must not list nodes or edges")
        return None, None
    if kind != "selection":
        return set(), set()

    selected_nodes = validate_string_id_list(
        scope.get("nodes", []), f"{path}.nodes", errors, known=node_ids
    )
    selected_edges = validate_string_id_list(
        scope.get("edges", []), f"{path}.edges", errors, known=edge_ids
    )
    if not selected_nodes and not selected_edges:
        errors.append(f"{path}: a selection must name at least one node or edge")
    return set(selected_nodes), set(selected_edges)


def validate_views(
    raw: object,
    path: str,
    node_ids: set[str],
    edge_ids: set[str],
    edges: list[dict[str, Any]],
    flow_ids: set[str],
    errors: list[str],
) -> tuple[set[str], dict[str, dict[str, Any]]]:
    values = as_list(raw, path, errors)
    if values is None:
        return set(), {}
    check_count(values, path, errors, "views")
    view_ids: list[str] = []
    view_info: dict[str, dict[str, Any]] = {}
    default_count = 0
    endpoints = {
        edge.get("id"): (edge.get("from"), edge.get("to"))
        for edge in edges
        if isinstance(edge.get("id"), str)
    }
    for index, raw_view in enumerate(values):
        view_path = f"{path}[{index}]"
        view = as_object(raw_view, view_path, errors)
        if view is None:
            continue
        lens = check_enum(view.get("lens"), LENS_VALUES, f"{view_path}.lens", errors)
        allowed = {"id", "title", "lens", "default", "summary"}
        allowed.add("scope" if lens == "architecture" else "flow")
        reject_unknown(view, allowed, view_path, errors)
        view_id = check_id(view.get("id"), f"{view_path}.id", errors)
        if view_id is not None:
            view_ids.append(view_id)
        title = as_string(
            view.get("title"), f"{view_path}.title", errors, required=True
        )
        summary = optional_string(view, "summary", view_path, errors)
        check_length(title, f"{view_path}.title", errors, maximum=80)
        check_length(summary, f"{view_path}.summary", errors, maximum=240)
        check_prose(title, f"{view_path}.title", errors)
        check_prose(summary, f"{view_path}.summary", errors)
        if "default" in view:
            default = check_bool(view["default"], f"{view_path}.default", errors)
            if default:
                default_count += 1

        info: dict[str, Any] = {"lens": lens}
        if lens == "architecture":
            selected_nodes, selected_edges = architecture_scope(
                view.get("scope"),
                f"{view_path}.scope",
                node_ids,
                edge_ids,
                errors,
            )
            raw_scope = view.get("scope")
            if (
                selected_edges is not None
                and isinstance(raw_scope, dict)
                and raw_scope.get("kind") == "selection"
                and "edges" not in raw_scope
            ):
                selected_edges.update(
                    edge_id
                    for edge_id, edge_endpoints in endpoints.items()
                    if edge_id is not None
                    and all(
                        isinstance(endpoint, str) and endpoint in selected_nodes
                        for endpoint in edge_endpoints
                    )
                )
            if selected_edges is not None:
                for edge_id in selected_edges:
                    edge_endpoints = endpoints.get(edge_id)
                    if edge_endpoints is not None:
                        selected_nodes.update(
                            endpoint
                            for endpoint in edge_endpoints
                            if isinstance(endpoint, str)
                        )
            info.update({"nodes": selected_nodes, "edges": selected_edges})
        elif lens == "data_flow":
            flow_id = as_string(
                view.get("flow"), f"{view_path}.flow", errors, required=True
            )
            if flow_id is not None and flow_id not in flow_ids:
                errors.append(f"{view_path}.flow: unknown flow {flow_id!r}")
            info["flow"] = flow_id
        if view_id is not None:
            view_info[view_id] = info
    check_unique(view_ids, f"{path}.id", errors)
    if default_count != 1:
        errors.append(f"{path}: exactly one view must set default to true")
    return set(view_ids), view_info


def validate_focus(
    raw: object,
    path: str,
    view: dict[str, Any],
    node_ids: set[str],
    edge_ids: set[str],
    message_ids_by_flow: dict[str, set[str]],
    errors: list[str],
) -> None:
    focus = as_object(raw, path, errors)
    if focus is None:
        return
    reject_unknown(focus, {"kind", "nodes", "edges", "messages"}, path, errors)
    kind = check_enum(focus.get("kind"), {"all", "selection"}, f"{path}.kind", errors)
    selection_keys = {"nodes", "edges", "messages"} & set(focus)
    if kind == "all":
        if selection_keys:
            errors.append(f"{path}: an all focus must not list elements")
        return
    if kind != "selection":
        return

    lens = view.get("lens")
    if lens == "architecture":
        if "messages" in focus:
            errors.append(f"{path}.messages: architecture views cannot focus messages")
        selected_nodes = validate_string_id_list(
            focus.get("nodes", []), f"{path}.nodes", errors, known=node_ids
        )
        selected_edges = validate_string_id_list(
            focus.get("edges", []), f"{path}.edges", errors, known=edge_ids
        )
        if not selected_nodes and not selected_edges:
            errors.append(f"{path}: an architecture focus must name a node or edge")

        visible_nodes = view.get("nodes")
        visible_edges = view.get("edges")
        if visible_nodes is not None:
            for node_id in selected_nodes:
                if node_id not in visible_nodes:
                    errors.append(f"{path}.nodes: node {node_id!r} is outside the view")
        if visible_edges is not None:
            for edge_id in selected_edges:
                if edge_id not in visible_edges:
                    errors.append(f"{path}.edges: edge {edge_id!r} is outside the view")
    elif lens == "data_flow":
        if "nodes" in focus or "edges" in focus:
            errors.append(f"{path}: data-flow views can focus only messages")
        known_messages = message_ids_by_flow.get(view.get("flow"), set())
        selected_messages = validate_string_id_list(
            focus.get("messages", []),
            f"{path}.messages",
            errors,
            known=known_messages,
        )
        if not selected_messages:
            errors.append(f"{path}: a data-flow focus must name a message")


def validate_walkthrough(
    raw: object,
    path: str,
    view_ids: set[str],
    view_info: dict[str, dict[str, Any]],
    node_ids: set[str],
    edge_ids: set[str],
    message_ids_by_flow: dict[str, set[str]],
    errors: list[str],
) -> None:
    value = as_object(raw, path, errors)
    if value is None:
        return
    reject_unknown(value, {"steps"}, path, errors)
    steps = as_list(value.get("steps"), f"{path}.steps", errors)
    if steps is None:
        return
    check_count(steps, f"{path}.steps", errors, "walkthrough_steps")
    step_ids: list[str] = []
    for index, raw_step in enumerate(steps):
        step_path = f"{path}.steps[{index}]"
        step = as_object(raw_step, step_path, errors)
        if step is None:
            continue
        reject_unknown(
            step, {"id", "heading", "body", "view", "focus", "files"}, step_path, errors
        )
        step_id = check_id(step.get("id"), f"{step_path}.id", errors)
        if step_id is not None:
            step_ids.append(step_id)
        heading = as_string(
            step.get("heading"), f"{step_path}.heading", errors, required=True
        )
        body = as_string(step.get("body"), f"{step_path}.body", errors, required=True)
        check_length(heading, f"{step_path}.heading", errors, maximum=100)
        check_length(body, f"{step_path}.body", errors, maximum=480)
        check_prose(heading, f"{step_path}.heading", errors)
        check_prose(body, f"{step_path}.body", errors)
        view_id = as_string(
            step.get("view"), f"{step_path}.view", errors, required=True
        )
        if view_id is not None and view_id not in view_ids:
            errors.append(f"{step_path}.view: unknown view {view_id!r}")
        elif view_id is not None and "focus" in step:
            validate_focus(
                step["focus"],
                f"{step_path}.focus",
                view_info[view_id],
                node_ids,
                edge_ids,
                message_ids_by_flow,
                errors,
            )
        validate_files(
            step.get("files", []), f"{step_path}.files", errors, required=True
        )
    check_unique(step_ids, f"{path}.steps.id", errors)


def validate_layout(
    raw: object, path: str, node_ids: set[str], errors: list[str]
) -> None:
    value = as_object(raw, path, errors)
    if value is None:
        return
    reject_unknown(value, {"rank"}, path, errors)
    ranks = as_object(value.get("rank"), f"{path}.rank", errors)
    if ranks is None:
        return
    for node_id, rank in ranks.items():
        if node_id not in node_ids:
            errors.append(f"{path}.rank.{node_id}: unknown node")
        check_nonnegative_int(rank, f"{path}.rank.{node_id}", errors, maximum=95)


def document_has_change(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    flows: list[dict[str, Any]],
) -> bool:
    if any(
        isinstance(item.get("delta"), str)
        and item.get("delta") in {"added", "modified", "removed"}
        for item in nodes
    ):
        return True
    if any(
        isinstance(item.get("delta"), str)
        and item.get("delta") in {"added", "modified", "removed"}
        for item in edges
    ):
        return True
    for flow in flows:
        messages = flow.get("messages")
        if not isinstance(messages, list):
            continue
        if any(
            isinstance(message, dict)
            and isinstance(message.get("delta"), str)
            and message.get("delta") in {"added", "modified", "removed"}
            for message in messages
        ):
            return True
    return False


def validate_view_coverage(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    flows: list[dict[str, Any]],
    views: dict[str, dict[str, Any]],
    errors: list[str],
) -> None:
    architecture_views = [
        view for view in views.values() if view.get("lens") == "architecture"
    ]
    data_flow_ids = {
        view.get("flow")
        for view in views.values()
        if view.get("lens") == "data_flow" and isinstance(view.get("flow"), str)
    }
    flow_participants: dict[str, set[str]] = {}
    for flow in flows:
        flow_id = flow.get("id")
        participants = flow.get("participants")
        if isinstance(flow_id, str) and isinstance(participants, list):
            flow_participants[flow_id] = {
                participant
                for participant in participants
                if isinstance(participant, str)
            }

    def changed(item: dict[str, Any]) -> bool:
        delta = item.get("delta")
        return isinstance(delta, str) and delta in {"added", "modified", "removed"}

    for index, node in enumerate(nodes):
        node_id = node.get("id")
        if not changed(node) or not isinstance(node_id, str):
            continue
        shown_in_architecture = any(
            view.get("nodes") is None or node_id in view.get("nodes", set())
            for view in architecture_views
        )
        shown_in_flow = any(
            node_id in flow_participants.get(flow_id, set())
            for flow_id in data_flow_ids
        )
        if not shown_in_architecture and not shown_in_flow:
            errors.append(
                f"$.nodes[{index}]: changed node {node_id!r} is outside every view"
            )

    for index, edge in enumerate(edges):
        edge_id = edge.get("id")
        if not changed(edge) or not isinstance(edge_id, str):
            continue
        shown = any(
            view.get("edges") is None or edge_id in view.get("edges", set())
            for view in architecture_views
        )
        if not shown:
            errors.append(
                f"$.edges[{index}]: changed edge {edge_id!r} is outside every view"
            )

    for flow_index, flow in enumerate(flows):
        flow_id = flow.get("id")
        messages = flow.get("messages")
        if not isinstance(flow_id, str) or not isinstance(messages, list):
            continue
        for message_index, message in enumerate(messages):
            if not isinstance(message, dict) or not changed(message):
                continue
            message_id = message.get("id")
            if flow_id not in data_flow_ids:
                errors.append(
                    f"$.flows[{flow_index}].messages[{message_index}]: "
                    f"changed message {message_id!r} is outside every view"
                )


def validate_delta_consistency(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    flows: list[dict[str, Any]],
    errors: list[str],
) -> None:
    node_deltas = {
        node.get("id"): node.get("delta")
        for node in nodes
        if isinstance(node.get("id"), str)
        and isinstance(node.get("delta"), str)
        and node.get("delta") in DELTA_VALUES
    }

    def check_endpoints(relation: dict[str, Any], relation_path: str) -> None:
        relation_delta = relation.get("delta")
        if not isinstance(relation_delta, str) or relation_delta not in DELTA_VALUES:
            return
        for key in ("from", "to"):
            endpoint = relation.get(key)
            endpoint_delta = (
                node_deltas.get(endpoint) if isinstance(endpoint, str) else None
            )
            incompatible = (
                (relation_delta == "added" and endpoint_delta == "removed")
                or (relation_delta == "removed" and endpoint_delta == "added")
                or (
                    relation_delta in {"modified", "unchanged"}
                    and endpoint_delta in {"added", "removed"}
                )
            )
            if incompatible:
                article = "an" if endpoint_delta == "added" else "a"
                errors.append(
                    f"{relation_path}.{key}: {relation_delta} relation cannot use "
                    f"{article} {endpoint_delta} node"
                )

    for edge_index, edge in enumerate(edges):
        check_endpoints(edge, f"$.edges[{edge_index}]")

    for flow_index, flow in enumerate(flows):
        messages = flow.get("messages")
        if not isinstance(messages, list):
            continue
        message_deltas = [
            message.get("delta")
            for message in messages
            if isinstance(message, dict)
            and isinstance(message.get("delta"), str)
            and message.get("delta") in DELTA_VALUES
        ]
        flow_delta = flow.get("delta")
        if flow_delta == "unchanged" and any(
            delta != "unchanged" for delta in message_deltas
        ):
            errors.append(
                f"$.flows[{flow_index}].delta: unchanged flow requires unchanged messages"
            )
        elif flow_delta == "added" and message_deltas:
            if "added" not in message_deltas or "removed" in message_deltas:
                errors.append(
                    f"$.flows[{flow_index}].delta: added flow requires an added message "
                    "and cannot contain removed messages"
                )
        elif flow_delta == "removed" and message_deltas:
            if "removed" not in message_deltas or "added" in message_deltas:
                errors.append(
                    f"$.flows[{flow_index}].delta: removed flow requires a removed message "
                    "and cannot contain added messages"
                )
        elif (
            flow_delta == "modified"
            and message_deltas
            and not any(delta != "unchanged" for delta in message_deltas)
        ):
            errors.append(
                f"$.flows[{flow_index}].delta: modified flow requires a changed message"
            )
        for message_index, message in enumerate(messages):
            if isinstance(message, dict):
                check_endpoints(
                    message,
                    f"$.flows[{flow_index}].messages[{message_index}]",
                )


def validate(document: object) -> list[str]:
    errors: list[str] = []
    graph = as_object(document, "$", errors)
    if graph is None:
        return errors

    reject_unknown(
        graph,
        {
            "schema_version",
            "title",
            "summary",
            "favicon",
            "provenance",
            "stats",
            "lanes",
            "nodes",
            "edges",
            "flows",
            "views",
            "walkthrough",
            "layout",
        },
        "$",
        errors,
    )
    version = as_string(
        graph.get("schema_version"), "$.schema_version", errors, required=True
    )
    if version is not None and version != SCHEMA_VERSION:
        errors.append(f"$.schema_version: expected {SCHEMA_VERSION!r}")

    title = as_string(graph.get("title"), "$.title", errors, required=True)
    summary = as_string(graph.get("summary"), "$.summary", errors, required=True)
    check_length(title, "$.title", errors, maximum=100)
    check_length(summary, "$.summary", errors, maximum=480)
    check_prose(title, "$.title", errors)
    check_prose(summary, "$.summary", errors)
    if "favicon" in graph:
        favicon = as_string(graph["favicon"], "$.favicon", errors, required=True)
        check_length(favicon, "$.favicon", errors, maximum=16)

    validate_provenance(graph.get("provenance"), "$.provenance", errors)
    if "stats" in graph:
        validate_stats(graph["stats"], "$.stats", errors)
    lane_ids = validate_lanes(graph.get("lanes"), "$.lanes", errors)
    node_ids, nodes = validate_nodes(graph.get("nodes"), "$.nodes", lane_ids, errors)
    edge_ids, edges = validate_edges(graph.get("edges"), "$.edges", node_ids, errors)
    flow_ids, message_ids_by_flow, flows = validate_flows(
        graph.get("flows"), "$.flows", node_ids, errors
    )
    view_ids, view_info = validate_views(
        graph.get("views"),
        "$.views",
        node_ids,
        edge_ids,
        edges,
        flow_ids,
        errors,
    )
    if "walkthrough" in graph:
        validate_walkthrough(
            graph["walkthrough"],
            "$.walkthrough",
            view_ids,
            view_info,
            node_ids,
            edge_ids,
            message_ids_by_flow,
            errors,
        )
    if "layout" in graph:
        validate_layout(graph["layout"], "$.layout", node_ids, errors)

    if not document_has_change(nodes, edges, flows):
        errors.append("$: include at least one added, modified, or removed element")
    validate_delta_consistency(nodes, edges, flows, errors)
    validate_view_coverage(nodes, edges, flows, view_info, errors)
    return errors


def fit_warnings(document: dict[str, Any]) -> list[str]:
    """Return display text that is valid but too long to fit the rendered box."""
    warnings: list[str] = []

    participants = {
        participant
        for flow in document["flows"]
        for participant in flow["participants"]
    }

    def check(value: object, path: str, kind: str, in_flow: bool = False) -> None:
        limit = FLOW_FIT_LIMITS[kind] if in_flow else FIT_LIMITS[kind]
        if isinstance(value, str) and len(value) > limit:
            where = " in a data-flow view" if in_flow else ""
            warnings.append(
                f"{path}: {kind} has {len(value)} characters; about {limit} fit{where}"
            )

    for index, node in enumerate(document["nodes"]):
        in_flow = node["id"] in participants
        for field in ("label", "subtitle"):
            check(
                node.get(field),
                f"$.nodes[{index}].{field}",
                f"node {field}",
                in_flow,
            )
    for index, edge in enumerate(document["edges"]):
        check(edge.get("label"), f"$.edges[{index}].label", "edge label")
    return warnings


# Layout constants copied from renderArchitecture in assets/explainer.html.
LAYOUT = {
    "margin_x": 50,
    "lane_width": 230,
    "lane_gap": 60,
    "node_y": 116,
    "rank_pitch": 126,
    "node_width": 188,
}
# Edge labels use a 10 pixel monospace font. Characters are about 6.0 pixels
# wide in common fonts and 5.5 in the narrowest, so the check uses 5.5 and
# reports only collisions that happen even with the narrowest font.
EDGE_LABEL_CHAR_WIDTH = 5.5
EDGE_LABEL_ABOVE, EDGE_LABEL_BELOW = 9.0, 2.0


def node_ranks(document: dict[str, Any]) -> dict[str, int]:
    """Mirror rankNodes in the template: the row of each node within its lane."""
    nodes = document["nodes"]
    index = {node["id"]: position for position, node in enumerate(nodes)}
    lane_of = {node["id"]: node["lane"] for node in nodes}
    incoming: dict[str, list[str]] = {node["id"]: [] for node in nodes}
    for edge in document["edges"]:
        if lane_of[edge["from"]] == lane_of[edge["to"]]:
            incoming[edge["to"]].append(edge["from"])
    for parents in incoming.values():
        parents.sort(key=lambda node_id: index[node_id])
    hints = document.get("layout", {}).get("rank", {})
    memo: dict[str, int] = {}
    visiting: set[str] = set()

    def depth(node_id: str) -> int:
        if node_id in memo:
            return memo[node_id]
        if node_id in visiting:
            return 0
        visiting.add(node_id)
        best = 0
        for parent in incoming[node_id]:
            if parent not in visiting:
                best = max(best, depth(parent) + 1)
        visiting.discard(node_id)
        memo[node_id] = max(best, hints.get(node_id, 0))
        return memo[node_id]

    for node in nodes:
        depth(node["id"])
    result: dict[str, int] = {}
    by_lane: dict[str, list[dict[str, Any]]] = {}
    for node in nodes:
        by_lane.setdefault(node["lane"], []).append(node)
    for members in by_lane.values():
        used: set[int] = set()
        members.sort(key=lambda n: (memo[n["id"]], index[n["id"]]))
        for node in members:
            rank = memo[node["id"]]
            while rank in used:
                rank += 1
            used.add(rank)
            result[node["id"]] = rank
    return result


def edge_label_collisions(document: dict[str, Any]) -> list[str]:
    """Predict edge labels that the template draws on a node or on another label.

    This repeats the template's architecture layout, so it is exact for
    positions. Only the text width is estimated, with the narrowest common
    font, so a reported collision also appears in the browser audit.
    """
    lane_ids = [lane["id"] for lane in document["lanes"]]
    nodes_by_id = {node["id"]: node for node in document["nodes"]}
    ranks = node_ranks(document)
    warnings: list[str] = []
    reported: set[str] = set()
    for view in document["views"]:
        if view.get("lens") == "data_flow":
            continue
        scope = view.get("scope") or {"kind": "all"}
        shown = view_node_ids(document, view)
        if scope.get("kind") == "selection" and "edges" in scope:
            selected = set(scope["edges"])
            edges = [e for e in document["edges"] if e["id"] in selected]
        elif scope.get("kind") == "selection":
            edges = [e for e in document["edges"] if e["from"] in shown and e["to"] in shown]
        else:
            edges = list(document["edges"])
        active = [lane for lane in lane_ids if any(nodes_by_id[n]["lane"] == lane for n in shown)]
        geometry: dict[str, dict[str, float]] = {}
        for node_id in shown:
            node = nodes_by_id[node_id]
            lane_position = active.index(node["lane"])
            x = (
                LAYOUT["margin_x"]
                + lane_position * (LAYOUT["lane_width"] + LAYOUT["lane_gap"])
                + (LAYOUT["lane_width"] - LAYOUT["node_width"]) / 2
            )
            y = LAYOUT["node_y"] + ranks[node_id] * LAYOUT["rank_pitch"]
            height = 78 + (14 if node.get("subtitle") else 0) + (13 if node.get("badges") else 0)
            geometry[node_id] = {
                "x": x, "y": y, "w": LAYOUT["node_width"], "h": height,
                "cx": x + LAYOUT["node_width"] / 2, "cy": y + height / 2,
                "lane": lane_position,
            }
        labels: list[tuple[str, str, float, float, float, float]] = []
        for edge in edges:
            text = edge.get("label")
            if not text or edge["from"] not in geometry or edge["to"] not in geometry:
                continue
            a, b = geometry[edge["from"]], geometry[edge["to"]]
            if a["lane"] == b["lane"]:
                down = b["cy"] >= a["cy"]
                start = a["y"] + a["h"] if down else a["y"]
                end = b["y"] if down else b["y"] + b["h"]
                label_x, label_y = a["cx"] + 7, (start + end) / 2
            else:
                forward = b["cx"] > a["cx"]
                start_x = a["x"] + a["w"] if forward else a["x"]
                end_x = b["x"] if forward else b["x"] + b["w"]
                label_x = (start_x + end_x) / 2
                dy = abs(a["cy"] - b["cy"])
                label_y = a["cy"] - 8 if dy < 2 else min(a["cy"], b["cy"]) + dy / 2 - 7
            half = len(text) * EDGE_LABEL_CHAR_WIDTH / 2
            labels.append(
                (edge["id"], text, label_x - half, label_y - EDGE_LABEL_ABOVE,
                 label_x + half, label_y + EDGE_LABEL_BELOW)
            )

        for position, label in enumerate(labels):
            hit = None
            for node_id, box in geometry.items():
                if (
                    label[2] < box["x"] + box["w"] and box["x"] < label[4]
                    and label[3] < box["y"] + box["h"] and box["y"] < label[5]
                ):
                    hit = f"node {node_id!r}"
                    break
            if hit is None:
                for other in labels[position + 1:]:
                    if label[2] < other[4] and other[2] < label[4] and label[3] < other[5] and other[3] < label[5]:
                        hit = f"the label of edge {other[0]!r}"
                        break
            if hit and label[0] not in reported:
                reported.add(label[0])
                warnings.append(
                    f"$.edges: label {label[1]!r} of edge {label[0]!r} is drawn on {hit} "
                    f"in view {view['id']!r}; drop the label or move its text to the edge summary"
                )
    return warnings


def view_node_ids(document: dict[str, Any], view: dict[str, Any]) -> set[str]:
    """Return the IDs of the nodes that one view draws."""
    if view.get("lens") == "data_flow":
        flow = next((f for f in document["flows"] if f["id"] == view.get("flow")), None)
        return set(flow["participants"]) if flow else set()
    scope = view.get("scope") or {"kind": "all"}
    if scope.get("kind") != "selection":
        return {node["id"] for node in document["nodes"]}
    nodes = set(scope.get("nodes", []))
    if "edges" in scope:
        selected = set(scope["edges"])
        edges = [e for e in document["edges"] if e["id"] in selected]
    else:
        edges = [e for e in document["edges"] if e["from"] in nodes and e["to"] in nodes]
    for edge in edges:
        nodes.update((edge["from"], edge["to"]))
    return nodes


def budget_warnings(document: dict[str, Any]) -> list[str]:
    """Return budget warnings: the graph is above an upper readability target."""
    warnings: list[str] = []
    for index, view in enumerate(document["views"]):
        count = len(view_node_ids(document, view))
        limit = BUDGET_TARGETS["nodes in a view"]
        if count > limit:
            warnings.append(
                f"$.views[{index}]: view {view['id']!r} shows {count} nodes; "
                f"the target is at most {limit} per view"
            )
    steps = document.get("walkthrough", {}).get("steps", [])
    counts = {
        "views": ("$.views", len(document["views"])),
        "lanes": ("$.lanes", len(document["lanes"])),
        "walkthrough steps": ("$.walkthrough.steps", len(steps)),
    }
    for key, (path, count) in counts.items():
        if count > BUDGET_TARGETS[key]:
            warnings.append(
                f"{path}: {count} {key}; the target is at most {BUDGET_TARGETS[key]}"
            )
    return warnings


def comprehension_warnings(document: dict[str, Any]) -> list[str]:
    """Return warnings for missing text that a cold reader needs.

    Each check is mechanical: it looks for an absent field, never for the
    quality of a field that is present.
    """
    warnings: list[str] = []
    for index, lane in enumerate(document["lanes"]):
        if not lane.get("subtitle"):
            warnings.append(
                f"$.lanes[{index}]: lane {lane['id']!r} has no subtitle; "
                "it should say what runs or lives there"
            )
    for index, node in enumerate(document["nodes"]):
        if node["delta"] != "unchanged" and not node.get("summary"):
            warnings.append(
                f"$.nodes[{index}]: {node['delta']} node {node['id']!r} has no summary; "
                "the reader sees only its label until it is selected"
            )
    for index, edge in enumerate(document["edges"]):
        if (
            edge["delta"] != "unchanged"
            and not edge.get("label")
            and not edge.get("summary")
        ):
            warnings.append(
                f"$.edges[{index}]: {edge['delta']} edge {edge['id']!r} has neither "
                "a label nor a summary"
            )
    views = document["views"]
    if len(views) > 1:
        for index, view in enumerate(views):
            if not view.get("summary"):
                warnings.append(
                    f"$.views[{index}]: view {view['id']!r} has no summary; "
                    "it is the only text that says why this view exists"
                )
    if "walkthrough" not in document and (views and (len(views) > 1 or document["flows"])):
        warnings.append(
            "$.walkthrough: the graph has several views or a flow but no walkthrough"
        )
    return warnings


BROWSER_NAMES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "chrome",
    "microsoft-edge",
    "microsoft-edge-stable",
    "msedge",
)
MACOS_BROWSERS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",
)
WINDOWS_BROWSERS = (
    ("PROGRAMFILES", "Google/Chrome/Application/chrome.exe"),
    ("PROGRAMFILES(X86)", "Google/Chrome/Application/chrome.exe"),
    ("LOCALAPPDATA", "Google/Chrome/Application/chrome.exe"),
    ("PROGRAMFILES", "Chromium/Application/chrome.exe"),
    ("PROGRAMFILES(X86)", "Microsoft/Edge/Application/msedge.exe"),
    ("PROGRAMFILES", "Microsoft/Edge/Application/msedge.exe"),
)


def find_browser(explicit: str | None = None) -> tuple[str | None, str]:
    """Return an installed Chromium-family executable, or None and a reason.

    The order is the --browser flag, then the environment variable, then
    names on PATH, then the usual macOS and Windows install paths. An explicit
    path that does not work is an error; it does not fall back to a search.
    """
    override = explicit or os.environ.get(BROWSER_ENV)
    if override:
        source = "--browser" if explicit else BROWSER_ENV
        resolved = shutil.which(override)
        if resolved is None:
            return None, f"{source} points to {override!r}, which is not an executable"
        return resolved, ""
    for name in BROWSER_NAMES:
        resolved = shutil.which(name)
        if resolved:
            return resolved, ""
    for candidate in MACOS_BROWSERS:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate, ""
    for variable, relative in WINDOWS_BROWSERS:
        base = os.environ.get(variable)
        if base:
            candidate = os.path.join(base, *relative.split("/"))
            if os.path.isfile(candidate):
                return candidate, ""
    return None, (
        "no Chrome, Chromium, or Edge found on PATH or in the usual install "
        f"locations (set {BROWSER_ENV} or pass --browser)"
    )


AUDIT_HOOK = (
    "<script>window.addEventListener('load',function(){setTimeout(function(){"
    "var pre=document.createElement('pre');pre.id='" + AUDIT_RESULT_ID + "';"
    "try{pre.textContent=JSON.stringify(window.prExplainerAudit())}"
    "catch(e){pre.textContent='ERROR '+e}"
    "document.body.appendChild(pre)},300)});</script>"
)


def problem_hint(problem: str) -> str:
    """Return a short instruction for fixing one audit problem, or an empty string."""
    if problem.startswith("text crosses its box"):
        return "shorten the text, or move it to the summary"
    if problem.startswith(("labels overlap", "label sits on a node")):
        if "message " in problem:
            return "shorten the message label"
        return "drop the edge label or move its text to the edge summary"
    if problem.startswith("default view fits only"):
        return "cut nodes from the default view"
    if problem.startswith("focus covers"):
        return "focus fewer elements or use a narrower view"
    if problem.startswith("focus selects nothing"):
        return "focus an element that the step's view shows"
    if problem.startswith("text could not be measured"):
        return "run the interactive browser check for this view"
    return ""


def format_audit(result: object) -> tuple[int, list[str]]:
    """Turn the audit JSON into an exit code and compact output lines."""
    if not isinstance(result, dict) or not isinstance(result.get("views"), list):
        return EXIT_AUDIT_NOT_RUN, ["Audit did not run: unexpected audit result shape"]
    lines: list[str] = []
    for kind, entries in (("view", result["views"]), ("step", result.get("steps", []))):
        for entry in entries:
            for problem in entry.get("problems", []):
                hint = problem_hint(problem)
                suffix = f". Fix: {hint}" if hint else ""
                lines.append(f"{kind} {entry.get('id')}: {problem}{suffix}")
    if lines:
        noun = "problem" if len(lines) == 1 else "problems"
        lines.append(f"Audit found {len(lines)} {noun}.")
        return EXIT_PROBLEMS, lines
    views = len(result["views"])
    steps = len(result.get("steps", []))
    return 0, [f"Audit passed: {views} views and {steps} walkthrough steps, no problems."]


def extract_audit_result(dom: str) -> object:
    """Read the hook's JSON out of a dumped DOM. Raises ValueError if absent."""
    match = re.search(
        r'<pre id="' + AUDIT_RESULT_ID + r'">(.*?)</pre>', dom, re.DOTALL
    )
    if match is None:
        raise ValueError("the page produced no audit result")
    text = html.unescape(match.group(1))
    if text.startswith("ERROR"):
        raise ValueError(f"the audit raised an error: {text[:200]}")
    return json.loads(text)


def run_audit(page_path: pathlib.Path, browser: str) -> tuple[int, list[str]]:
    """Run window.prExplainerAudit() in headless Chrome on a hooked temp copy.

    The page at page_path is not modified. Raw DOM output stays inside this
    function; the caller gets only the compact lines.
    """
    page = page_path.read_text(encoding="utf-8")
    if page.count("</body>") != 1:
        return EXIT_AUDIT_NOT_RUN, ["Audit did not run: page has no single </body>"]
    with tempfile.TemporaryDirectory(prefix="pr-explainer-audit-") as directory:
        root = pathlib.Path(directory)
        copy = root / "audit.html"
        copy.write_text(page.replace("</body>", AUDIT_HOOK + "</body>"), encoding="utf-8")
        command = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--window-size=1440,900",
            "--virtual-time-budget=5000",
            f"--user-data-dir={root / 'profile'}",
            "--no-first-run",
            "--no-default-browser-check",
            "--dump-dom",
            copy.as_uri(),
        ]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.insert(2, "--no-sandbox")
        failure = ""
        result: object = None
        for attempt in range(2):
            try:
                completed = subprocess.run(
                    command,
                    check=False,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=AUDIT_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired:
                return EXIT_AUDIT_NOT_RUN, [
                    f"Audit did not run: the browser timed out after {AUDIT_TIMEOUT_SECONDS} seconds"
                ]
            except OSError as exc:
                return EXIT_AUDIT_NOT_RUN, [
                    f"Audit did not run: cannot start the browser: {exc}"
                ]
            try:
                result = extract_audit_result(completed.stdout)
                break
            except ValueError as exc:
                # A headless browser occasionally exits before the hook runs; retry once.
                failure = f"Audit did not run: {exc} (browser exit status {completed.returncode})"
        else:
            return EXIT_AUDIT_NOT_RUN, [failure]
    return format_audit(result)


def load_graph(path: pathlib.Path) -> object:
    def reject_constant(value: str) -> None:
        raise ValueError(f"non-finite JSON number {value}")

    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key {key!r}")
            result[key] = value
        return result

    with path.open(encoding="utf-8") as source:
        return json.load(
            source,
            parse_constant=reject_constant,
            object_pairs_hook=reject_duplicate_keys,
        )


def render(document: dict[str, Any], template: str) -> str:
    for placeholder in (
        GRAPH_PLACEHOLDER,
        DESCRIPTION_PLACEHOLDER,
        FAVICON_PLACEHOLDER,
        TITLE_PLACEHOLDER,
    ):
        if template.count(placeholder) != 1:
            raise ValueError(
                f"template must contain one exact placeholder: {placeholder}"
            )

    encoded = (
        json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    page = template.replace(
        GRAPH_PLACEHOLDER,
        f'<script id="graph" type="application/json">{encoded}</script>',
    )
    page = page.replace(
        DESCRIPTION_PLACEHOLDER,
        f'<meta name="description" content="{html.escape(document["summary"], quote=True)}">',
    )
    page = page.replace(
        TITLE_PLACEHOLDER,
        f"<title>{html.escape(document['title'])}</title>",
    )
    favicon = document.get("favicon")
    favicon_tag = ""
    if isinstance(favicon, str) and favicon:
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            '<text y=".9em" font-size="90">'
            f"{html.escape(favicon)}</text></svg>"
        )
        favicon_tag = (
            '<link rel="icon" href="data:image/svg+xml,' f"{quote(svg, safe='')}\">"
        )
    return page.replace(FAVICON_PLACEHOLDER, favicon_tag)


def write_atomic(path: pathlib.Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary_path = pathlib.Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as target:
            target.write(content)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary_path, path)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise


def graph_counts(document: dict[str, Any]) -> str:
    steps = document.get("walkthrough", {}).get("steps", [])

    def count(label: str, values: list[Any]) -> str:
        suffix = "" if len(values) == 1 else "s"
        return f"{len(values)} {label}{suffix}"

    return (
        f"{count('node', document['nodes'])}, {count('edge', document['edges'])}, "
        f"{count('flow', document['flows'])}, {count('view', document['views'])}, "
        f"{count('walkthrough step', steps)}"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build.py",
        description="Validate a PR explainer graph and build one self-contained HTML page.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "warnings (stderr):\n"
            "  defect:  text that does not fit its box, or text a reader needs is missing. Fix it.\n"
            "  budget:  the graph is above a readability target. Cut, or keep it and state\n"
            "           in your result why the change needs the size.\n"
            "\n"
            "exit codes:\n"
            "  0  success (with --audit, the audit passed)\n"
            "  1  input, validation, or output error\n"
            "  2  usage error\n"
            "  3  the audit found layout problems\n"
            "  4  the audit did not run (no browser, or the headless run failed or timed out);\n"
            "     fall back to the interactive browser check\n"
            f"\nSet {BROWSER_ENV} or pass --browser to choose the browser."
        ),
    )
    parser.add_argument("graph", help="graph JSON file")
    parser.add_argument("output", nargs="?", help="HTML file to write; must end in .html")
    parser.add_argument(
        "--check", action="store_true", help="validate only; write nothing"
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        help="after building, run the layout audit in headless Chrome or Chromium "
        "and print one line per problem",
    )
    parser.add_argument("--browser", help="browser executable for --audit")
    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv[1:])
    if args.check == (args.output is not None):
        parser.error("give either OUT.html or --check")
    if args.audit and args.check:
        parser.error("--audit needs OUT.html and cannot be combined with --check")
    if args.browser and not args.audit:
        parser.error("--browser only applies with --audit")

    input_path = pathlib.Path(args.graph).expanduser()
    check_only = args.check
    output_path = None if check_only else pathlib.Path(args.output).expanduser()
    if output_path is not None and output_path.suffix.lower() != ".html":
        print("error: output path must end in .html", file=sys.stderr)
        return 2

    try:
        document = load_graph(input_path)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: cannot read graph: {exc}", file=sys.stderr)
        return 1

    errors = validate(document)
    if errors:
        print("graph validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    assert isinstance(document, dict)
    counts = graph_counts(document)
    for defect in (
        fit_warnings(document)
        + edge_label_collisions(document)
        + comprehension_warnings(document)
    ):
        print(f"defect: {defect}", file=sys.stderr)
    for budget in budget_warnings(document):
        print(f"budget: {budget}", file=sys.stderr)
    if check_only:
        print(f"Graph is valid: {counts}.")
        return 0

    assert output_path is not None
    try:
        input_resolved = input_path.resolve()
        output_resolved = output_path.resolve()
        template_resolved = TEMPLATE.resolve()
        if output_resolved in {input_resolved, template_resolved}:
            print(
                "error: output must not overwrite the graph or template",
                file=sys.stderr,
            )
            return 1
        template = TEMPLATE.read_text(encoding="utf-8")
        page = render(document, template)
        write_atomic(output_path, page)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"error: cannot build page: {exc}", file=sys.stderr)
        return 1

    print(f"Built {output_path}: {counts}.")
    if not args.audit:
        return 0

    browser, reason = find_browser(args.browser)
    if browser is None:
        print(f"Audit did not run: {reason}")
        return EXIT_AUDIT_NOT_RUN
    status, lines = run_audit(output_path, browser)
    print("\n".join(lines))
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
