from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys
import os
import tempfile
import unittest
from unittest import mock

SKILL = pathlib.Path(__file__).resolve().parents[1]
MODULE_PATH = SKILL / "scripts" / "build.py"
TEMPLATE = SKILL / "assets" / "explainer.html"
FIXTURE = SKILL / "references" / "examples" / "wiki-poc.json"
GRAPH_FORMAT = SKILL / "references" / "graph-format.md"

SPEC = importlib.util.spec_from_file_location("pr_explainer_build", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)


def source(path: str, line: int, revision: str = "head") -> dict:
    return {"path": path, "start_line": line, "revision": revision}


def minimal_document() -> dict:
    return {
        "schema_version": "0.4.0",
        "title": "Queue moves work",
        "summary": "The API now queues work for a worker.",
        "favicon": "🔎",
        "provenance": {
            "repository": "acme/app",
            "base": "a1b2c3d",
            "head": "d4e5f6a",
            "inspected_on": "2026-09-11",
        },
        "stats": {
            "chips": [
                {"label": "Files", "value": "2", "tone": "modified"},
            ]
        },
        "lanes": [
            {"id": "api", "label": "API"},
            {"id": "worker", "label": "Worker"},
        ],
        "nodes": [
            {
                "id": "route",
                "label": "POST /work",
                "kind": "route",
                "delta": "modified",
                "lane": "api",
                "summary": "Queues work.",
                "files": [source("src/api.py", 10)],
            },
            {
                "id": "queue",
                "label": "Work queue",
                "kind": "queue",
                "delta": "added",
                "lane": "worker",
                "files": [source("src/worker.py", 1)],
            },
        ],
        "edges": [
            {
                "id": "enqueue",
                "from": "route",
                "to": "queue",
                "label": "enqueue",
                "kind": "queue",
                "delta": "added",
                "emphasis": "hero",
                "files": [source("src/api.py", 18)],
            }
        ],
        "flows": [
            {
                "id": "work",
                "title": "Queued work",
                "delta": "modified",
                "participants": ["route", "queue"],
                "messages": [
                    {
                        "id": "send",
                        "from": "route",
                        "to": "queue",
                        "label": "enqueue",
                        "kind": "async",
                        "delta": "added",
                        "files": [source("src/api.py", 18)],
                    }
                ],
            }
        ],
        "views": [
            {
                "id": "overview",
                "title": "Architecture",
                "lens": "architecture",
                "default": True,
                "scope": {"kind": "all"},
            },
            {
                "id": "work-flow",
                "title": "Data flow",
                "lens": "data_flow",
                "flow": "work",
            },
        ],
        "walkthrough": {
            "steps": [
                {
                    "id": "queued",
                    "heading": "The API now queues work",
                    "body": "The request no longer waits for the worker.",
                    "view": "overview",
                    "focus": {
                        "kind": "selection",
                        "nodes": ["route", "queue"],
                        "edges": ["enqueue"],
                    },
                    "files": [source("src/api.py", 10)],
                },
                {
                    "id": "flow",
                    "heading": "The worker receives it later",
                    "body": "The queue separates request work from background work.",
                    "view": "work-flow",
                    "focus": {"kind": "selection", "messages": ["send"]},
                    "files": [source("src/worker.py", 1)],
                },
            ]
        },
        "layout": {"rank": {"route": 0, "queue": 1}},
    }


def many_nodes_document(count: int) -> dict:
    document = minimal_document()
    template = document["nodes"][0]
    document["nodes"] = [
        dict(template, id=f"n{index}", label=f"Node {index}", lane=template["lane"])
        for index in range(count)
    ]
    document["edges"] = []
    document["flows"] = []
    document["views"] = [
        {"id": "overview", "title": "Architecture", "lens": "architecture",
         "default": True, "scope": {"kind": "all"}}
    ]
    document["walkthrough"]["steps"] = [
        {**step, "view": "overview", "focus": {"kind": "all"}}
        for step in document["walkthrough"]["steps"]
    ]
    document.pop("layout", None)
    return document


def errors_for(mutator) -> list[str]:
    document = minimal_document()
    mutator(document)
    return build.validate(document)


class ValidationTests(unittest.TestCase):
    def test_minimal_document_validates_and_renders(self) -> None:
        document = minimal_document()
        self.assertEqual(build.validate(document), [])
        template = TEMPLATE.read_text(encoding="utf-8")
        page = build.render(document, template)
        self.assertTrue(page.lower().startswith("<!doctype html>"))
        self.assertIn("Queue moves work", page)
        self.assertIn('content="The API now queues work for a worker."', page)
        self.assertIn('href="data:image/svg+xml,', page)

    def test_architecture_and_data_flow_can_stand_alone(self) -> None:
        architecture_only = minimal_document()
        architecture_only["flows"] = []
        architecture_only["views"] = [architecture_only["views"][0]]
        architecture_only.pop("walkthrough")
        self.assertEqual(build.validate(architecture_only), [])

        data_flow_only = minimal_document()
        data_flow_only["edges"] = []
        data_flow_only["views"] = [data_flow_only["views"][1]]
        data_flow_only["views"][0]["default"] = True
        data_flow_only.pop("walkthrough")
        self.assertEqual(build.validate(data_flow_only), [])

    def test_documented_example_and_fixture_validate(self) -> None:
        text = GRAPH_FORMAT.read_text(encoding="utf-8")
        raw = text.split("```json\n", 1)[1].split("\n```", 1)[0]
        documented = json.loads(raw)
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(build.validate(documented), [])
        self.assertEqual(build.validate(fixture), [])

    def test_wrong_shapes_return_errors_without_raising(self) -> None:
        for document in (None, [], {}, {"schema_version": "0.4.0", "lanes": None}):
            with self.subTest(document=document):
                self.assertTrue(build.validate(document))

        bad_revision = minimal_document()
        bad_revision["nodes"][0]["files"][0]["revision"] = []
        self.assertTrue(build.validate(bad_revision))

        bad_deltas = minimal_document()
        for node in bad_deltas["nodes"]:
            node["delta"] = []
        bad_deltas["edges"][0]["delta"] = {}
        bad_deltas["flows"][0]["messages"][0]["delta"] = []
        self.assertTrue(build.validate(bad_deltas))

        bad_messages = minimal_document()
        for node in bad_messages["nodes"]:
            node["delta"] = "unchanged"
            node["files"] = []
        bad_messages["edges"][0]["delta"] = "unchanged"
        bad_messages["edges"][0]["files"] = []
        bad_messages["flows"][0]["messages"] = None
        self.assertTrue(build.validate(bad_messages))

        bad_endpoint = minimal_document()
        bad_endpoint["views"][0]["scope"] = {
            "kind": "selection",
            "nodes": ["route", "queue"],
        }
        bad_endpoint["edges"][0]["from"] = []
        self.assertTrue(build.validate(bad_endpoint))

    def test_unknown_fields_are_rejected_at_every_depth(self) -> None:
        cases = [
            lambda doc: doc.__setitem__("mystery", True),
            lambda doc: doc["nodes"][0].__setitem__("row", 2),
            lambda doc: doc["nodes"][0]["files"][0].__setitem__("url", "x"),
            lambda doc: doc["flows"][0]["messages"][0].__setitem__("colour", "red"),
            lambda doc: doc["views"][0]["scope"].__setitem__("flow", "work"),
            lambda doc: doc["walkthrough"]["steps"][0]["focus"].__setitem__(
                "extra", []
            ),
        ]
        for mutator in cases:
            with self.subTest(mutator=mutator):
                self.assertTrue(
                    any("unknown field" in item for item in errors_for(mutator))
                )

    def test_ids_and_references_must_resolve(self) -> None:
        cases = [
            lambda doc: doc["lanes"][1].__setitem__("id", "api"),
            lambda doc: doc["nodes"][0].__setitem__("id", "bad id"),
            lambda doc: doc["nodes"][0].__setitem__("lane", "missing"),
            lambda doc: doc["edges"][0].__setitem__("to", "missing"),
            lambda doc: doc["flows"][0]["participants"].__setitem__(1, "missing"),
            lambda doc: doc["views"][1].__setitem__("flow", "missing"),
            lambda doc: doc["walkthrough"]["steps"][0].__setitem__("view", "missing"),
            lambda doc: doc["layout"]["rank"].__setitem__("missing", 1),
        ]
        for mutator in cases:
            with self.subTest(mutator=mutator):
                self.assertTrue(errors_for(mutator))

    def test_change_evidence_matches_revision(self) -> None:
        cases = [
            lambda doc: doc["nodes"][0].__setitem__("files", []),
            lambda doc: doc["nodes"][1]["files"][0].__setitem__("revision", "base"),
            lambda doc: doc["edges"][0]["files"][0].__setitem__("revision", "base"),
            lambda doc: doc["flows"][0]["messages"][0].__setitem__("files", []),
            lambda doc: doc["walkthrough"]["steps"][0].__setitem__("files", []),
        ]
        for mutator in cases:
            with self.subTest(mutator=mutator):
                self.assertTrue(errors_for(mutator))

        removed = minimal_document()
        removed["nodes"][1]["delta"] = "removed"
        removed["nodes"][1]["files"][0]["revision"] = "base"
        removed["edges"][0]["delta"] = "removed"
        removed["edges"][0]["files"][0]["revision"] = "base"
        removed["flows"][0]["messages"][0]["delta"] = "removed"
        removed["flows"][0]["messages"][0]["files"][0]["revision"] = "base"
        self.assertEqual(build.validate(removed), [])

    def test_file_paths_lines_and_provenance_are_strict(self) -> None:
        cases = [
            lambda doc: doc["nodes"][0]["files"][0].__setitem__("path", "/tmp/x"),
            lambda doc: doc["nodes"][0]["files"][0].__setitem__("path", "src/../x"),
            lambda doc: doc["nodes"][0]["files"][0].__setitem__(
                "path", "src/bad\nname.py"
            ),
            lambda doc: doc["nodes"][0]["files"][0].__setitem__("start_line", 0),
            lambda doc: doc["nodes"][0]["files"][0].__setitem__("start_line", 2**53),
            lambda doc: doc["nodes"][0]["files"][0].update(
                {"start_line": 9, "end_line": 8}
            ),
            lambda doc: doc["provenance"].__setitem__("base", "ABC1234"),
            lambda doc: doc["provenance"].__setitem__("head", "a1b2c3d"),
            lambda doc: doc["provenance"].__setitem__("inspected_on", "11-09-2026"),
            lambda doc: doc["layout"]["rank"].__setitem__("route", 96),
        ]
        for mutator in cases:
            with self.subTest(mutator=mutator):
                self.assertTrue(errors_for(mutator))

    def test_views_require_one_default_and_lens_specific_fields(self) -> None:
        self.assertTrue(
            errors_for(lambda doc: doc["views"][0].__setitem__("default", False))
        )
        self.assertTrue(
            errors_for(lambda doc: doc["views"][1].__setitem__("default", True))
        )
        self.assertTrue(
            errors_for(
                lambda doc: doc["walkthrough"]["steps"][1]["focus"].__setitem__(
                    "nodes", ["queue"]
                )
            )
        )
        self.assertTrue(
            errors_for(
                lambda doc: doc["walkthrough"]["steps"][0]["focus"].__setitem__(
                    "messages", ["send"]
                )
            )
        )

    def test_architecture_selection_derives_internal_edges(self) -> None:
        document = minimal_document()
        document["views"][0]["scope"] = {
            "kind": "selection",
            "nodes": ["route", "queue"],
        }
        self.assertEqual(build.validate(document), [])

        document["views"][0]["scope"]["edges"] = []
        document["walkthrough"]["steps"][0]["focus"].pop("edges")
        self.assertTrue(
            any("changed edge 'enqueue'" in item for item in build.validate(document))
        )

    def test_flow_message_kind_matches_endpoints(self) -> None:
        document = minimal_document()
        document["flows"][0]["messages"][0].update(
            {"from": "route", "to": "route", "kind": "sync"}
        )
        self.assertTrue(build.validate(document))
        document["flows"][0]["messages"][0]["kind"] = "self"
        self.assertEqual(build.validate(document), [])

    def test_document_requires_a_changed_element(self) -> None:
        document = minimal_document()
        for node in document["nodes"]:
            node["delta"] = "unchanged"
            node["files"] = []
        for edge in document["edges"]:
            edge["delta"] = "unchanged"
            edge["files"] = []
        for flow in document["flows"]:
            flow["delta"] = "unchanged"
            for message in flow["messages"]:
                message["delta"] = "unchanged"
                message["files"] = []
        self.assertTrue(
            any("at least one" in item for item in build.validate(document))
        )

    def test_every_changed_element_must_appear_in_a_view(self) -> None:
        hidden_node = minimal_document()
        hidden_node["nodes"].append(
            {
                "id": "hidden",
                "label": "Hidden worker",
                "kind": "job",
                "delta": "added",
                "lane": "worker",
                "files": [source("src/hidden.py", 1)],
            }
        )
        hidden_node["views"][0]["scope"] = {
            "kind": "selection",
            "nodes": ["route", "queue"],
        }
        self.assertTrue(
            any("changed node 'hidden'" in item for item in build.validate(hidden_node))
        )

        hidden_edge = minimal_document()
        hidden_edge["views"][0]["scope"] = {
            "kind": "selection",
            "nodes": ["route", "queue"],
            "edges": [],
        }
        hidden_edge["walkthrough"]["steps"][0]["focus"].pop("edges")
        self.assertTrue(
            any(
                "changed edge 'enqueue'" in item for item in build.validate(hidden_edge)
            )
        )

        hidden_message = minimal_document()
        hidden_message["views"] = [hidden_message["views"][0]]
        hidden_message["walkthrough"]["steps"] = [
            hidden_message["walkthrough"]["steps"][0],
            {
                **hidden_message["walkthrough"]["steps"][0],
                "id": "overview-again",
            },
        ]
        self.assertTrue(
            any(
                "changed message 'send'" in item
                for item in build.validate(hidden_message)
            )
        )

    def test_relationship_deltas_match_endpoint_revisions(self) -> None:
        added_to_removed = minimal_document()
        added_to_removed["nodes"][1]["delta"] = "removed"
        added_to_removed["nodes"][1]["files"][0]["revision"] = "base"
        errors = build.validate(added_to_removed)
        self.assertTrue(
            any("added relation cannot use a removed node" in item for item in errors)
        )

        modified_to_added = minimal_document()
        modified_to_added["edges"][0]["delta"] = "modified"
        errors = build.validate(modified_to_added)
        self.assertTrue(
            any("modified relation cannot use an added node" in item for item in errors)
        )

    def test_flow_delta_summarizes_message_deltas(self) -> None:
        unchanged = minimal_document()
        unchanged["flows"][0]["delta"] = "unchanged"
        self.assertTrue(
            any(
                "unchanged flow requires unchanged messages" in item
                for item in build.validate(unchanged)
            )
        )

        added = minimal_document()
        added["flows"][0]["delta"] = "added"
        added["flows"][0]["messages"][0]["delta"] = "removed"
        added["flows"][0]["messages"][0]["files"][0]["revision"] = "base"
        self.assertTrue(
            any(
                "added flow requires an added message" in item
                for item in build.validate(added)
            )
        )

        unchanged_messages = minimal_document()
        unchanged_messages["flows"][0]["messages"][0]["delta"] = "unchanged"
        unchanged_messages["flows"][0]["messages"][0]["files"] = []
        self.assertTrue(
            any(
                "modified flow requires a changed message" in item
                for item in build.validate(unchanged_messages)
            )
        )

    def test_prose_rule_ignores_inline_code(self) -> None:
        document = minimal_document()
        document["summary"] = "Authored prose — fails."
        self.assertTrue(any("dash" in item for item in build.validate(document)))
        document["summary"] = "The identifier is `left—right`."
        self.assertEqual(build.validate(document), [])

    def test_render_escapes_script_tokens_and_has_local_controls(self) -> None:
        document = minimal_document()
        document["summary"] = "The parser treats `<script>` as data."
        template = TEMPLATE.read_text(encoding="utf-8")
        page = build.render(document, template)
        self.assertIn("\\u003cscript\\u003e", page)
        self.assertNotIn("https://fonts", page)
        self.assertIn("prefers-reduced-motion", page)
        self.assertIn("Content-Security-Policy", page)
        for forbidden in (
            "fetch(",
            "XMLHttpRequest",
            "WebSocket",
            "innerHTML",
            "localStorage",
            "sessionStorage",
        ):
            self.assertNotIn(forbidden, page)
        for delta in ("added", "modified", "removed", "unchanged"):
            self.assertIn(f".delta-{delta}", page)
        for term in ("theme", "zoom", "fit", "walkthrough"):
            self.assertIn(term, page.lower())

    def test_loader_rejects_nonstandard_json_numbers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "graph.json"
            path.write_text('{"rank": NaN}', encoding="utf-8")
            with self.assertRaises(ValueError):
                build.load_graph(path)
            path.write_text('{"rank": 1, "rank": 2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                build.load_graph(path)

    def test_check_and_build_both_reject_invalid_unicode(self) -> None:
        document = minimal_document()
        document["title"] = "bad\ud800title"
        self.assertTrue(any("Unicode" in item for item in build.validate(document)))
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            graph_path = root / "graph.json"
            graph_path.write_text(json.dumps(document), encoding="utf-8")
            for destination in ("--check", str(root / "page.html")):
                result = subprocess.run(
                    [sys.executable, str(MODULE_PATH), str(graph_path), destination],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn("validation failed", result.stderr)

    def test_cli_checks_and_builds_without_overwriting_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            graph_path = root / "graph.json"
            output_path = root / "page.html"
            graph_path.write_text(json.dumps(minimal_document()), encoding="utf-8")
            check = subprocess.run(
                [sys.executable, str(MODULE_PATH), str(graph_path), "--check"],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(check.returncode, 0, check.stderr)
            result = subprocess.run(
                [sys.executable, str(MODULE_PATH), str(graph_path), str(output_path)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(
                output_path.read_text(encoding="utf-8").startswith("<!doctype")
            )

            overwrite = subprocess.run(
                [sys.executable, str(MODULE_PATH), str(graph_path), str(graph_path)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(overwrite.returncode, 0)

    def test_fit_warnings_flag_text_that_overflows_the_box(self) -> None:
        document = minimal_document()
        self.assertEqual(build.fit_warnings(document), [])
        document["nodes"][0]["label"] = "UntrustedProductEditNormalizer"
        document["nodes"][0]["subtitle"] = "x" * 25
        document["edges"][0]["label"] = "enqueue the work for later"
        warnings = build.fit_warnings(document)
        self.assertEqual(len(warnings), 2)
        self.assertIn("$.nodes[0].label", warnings[0])
        self.assertIn("$.edges[0].label", warnings[1])

    def test_cli_reports_fit_warnings_without_failing(self) -> None:
        document = minimal_document()
        document["nodes"][0]["label"] = "UntrustedProductEditNormalizer"
        with tempfile.TemporaryDirectory() as directory:
            graph_path = pathlib.Path(directory) / "graph.json"
            graph_path.write_text(json.dumps(document), encoding="utf-8")
            check = subprocess.run(
                [sys.executable, str(MODULE_PATH), str(graph_path), "--check"],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn("defect: $.nodes[0].label", check.stderr)

    def test_flow_participants_use_the_narrower_box(self) -> None:
        document = minimal_document()
        participant = document["flows"][0]["participants"][0]
        node = next(n for n in document["nodes"] if n["id"] == participant)
        node["subtitle"] = "x" * 26
        warnings = build.fit_warnings(document)
        self.assertEqual(len(warnings), 1)
        self.assertIn("about 25 fit in a data-flow view", warnings[0])

    def test_budget_counts_the_nodes_that_one_view_shows(self) -> None:
        document = many_nodes_document(10)
        warnings = build.budget_warnings(document)
        self.assertEqual(len(warnings), 1)
        self.assertIn("$.views[0]: view 'overview' shows 10 nodes", warnings[0])

        document = many_nodes_document(12)
        ids = [node["id"] for node in document["nodes"]]
        document["views"] = [
            {"id": "first", "title": "A", "lens": "architecture", "default": True,
             "scope": {"kind": "selection", "nodes": ids[:6]}},
            {"id": "second", "title": "B", "lens": "architecture",
             "scope": {"kind": "selection", "nodes": ids[6:]}},
        ]
        self.assertEqual(build.budget_warnings(document), [])

    def test_budget_view_scope_includes_selected_edge_endpoints_and_flows(self) -> None:
        document = many_nodes_document(11)
        ids = [node["id"] for node in document["nodes"]]
        document["edges"] = [
            {"id": "e", "from": ids[0], "to": ids[10], "kind": "call", "delta": "added",
             "files": [source("a.py", 1)]}
        ]
        document["views"] = [
            {"id": "sel", "title": "S", "lens": "architecture", "default": True,
             "scope": {"kind": "selection", "nodes": ids[:9], "edges": ["e"]}}
        ]
        self.assertEqual(len(build.view_node_ids(document, document["views"][0])), 10)
        self.assertEqual(len(build.budget_warnings(document)), 1)
        document["flows"] = [
            {"id": "f", "title": "F", "delta": "unchanged", "participants": ids[:10],
             "messages": [{"id": "m", "from": ids[0], "to": ids[1], "label": "x",
                           "kind": "sync", "delta": "unchanged", "files": []}]}
        ]
        document["views"] = [{"id": "flow", "title": "F", "lens": "data_flow", "flow": "f"}]
        self.assertEqual(len(build.view_node_ids(document, document["views"][0])), 10)

    def test_budget_warns_above_four_views_five_lanes_and_seven_steps(self) -> None:
        document = minimal_document()
        document["views"] = [
            dict(document["views"][0], id=f"v{index}", default=index == 0) for index in range(5)
        ]
        document["lanes"] = [{"id": f"l{index}", "label": "L"} for index in range(6)]
        document["walkthrough"]["steps"] = [
            dict(document["walkthrough"]["steps"][0], id=f"s{index}") for index in range(8)
        ]
        warnings = build.budget_warnings(document)
        self.assertIn("$.views: 5 views; the target is at most 4", warnings)
        self.assertIn("$.lanes: 6 lanes; the target is at most 5", warnings)
        self.assertIn("$.walkthrough.steps: 8 walkthrough steps; the target is at most 7", warnings)
        self.assertEqual(len(warnings), 3)

    def test_cli_separates_defects_from_budget_warnings(self) -> None:
        document = many_nodes_document(10)
        document["nodes"][0]["label"] = "UntrustedProductEditNormalizer"
        with tempfile.TemporaryDirectory() as directory:
            graph_path = pathlib.Path(directory) / "graph.json"
            graph_path.write_text(json.dumps(document), encoding="utf-8")
            check = subprocess.run(
                [sys.executable, str(MODULE_PATH), str(graph_path), "--check"],
                check=False, capture_output=True, text=True,
            )
        self.assertEqual(check.returncode, 0, check.stderr)
        lines = check.stderr.splitlines()
        self.assertTrue(any(l.startswith("defect: $.nodes[0].label") for l in lines))
        self.assertTrue(
            any(l.startswith("budget: $.views[0]: view 'overview' shows 10 nodes") for l in lines)
        )
        self.assertFalse(any(l.startswith("warning:") for l in lines))

    def test_help_states_the_warning_policy_and_exit_codes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(MODULE_PATH), "--help"],
            check=False, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0)
        for text in ("defect:", "budget:", "state", "3  the audit found", "4  the audit did not run"):
            self.assertIn(text, result.stdout)

    def test_lanes_without_a_subtitle_are_a_defect(self) -> None:
        document = minimal_document()
        for lane in document["lanes"]:
            lane["subtitle"] = "Where it runs"
        self.assertFalse(any("$.lanes" in w for w in build.comprehension_warnings(document)))
        del document["lanes"][0]["subtitle"]
        warnings = [w for w in build.comprehension_warnings(document) if "$.lanes" in w]
        self.assertEqual(len(warnings), 1)
        self.assertIn("$.lanes[0]", warnings[0])

    def test_edge_labels_that_land_on_nodes_are_predicted(self) -> None:
        document = minimal_document()
        document.pop("layout")
        edge = document["edges"][0]
        node_lanes = {n["id"]: n["lane"] for n in document["nodes"]}
        self.assertNotEqual(node_lanes[edge["from"]], node_lanes[edge["to"]])
        edge["label"] = "enqueue"
        self.assertEqual(build.edge_label_collisions(document), [])
        edge["label"] = "enqueue the work for later x"
        warnings = build.edge_label_collisions(document)
        self.assertEqual(len(warnings), 1)
        self.assertIn(f"edge {edge['id']!r}", warnings[0])
        self.assertIn("drop the label or move its text to the edge summary", warnings[0])
        del edge["label"]
        self.assertEqual(build.edge_label_collisions(document), [])

    def test_node_ranks_follow_same_lane_edges_and_hints(self) -> None:
        document = many_nodes_document(3)
        ids = [node["id"] for node in document["nodes"]]
        self.assertEqual(sorted(build.node_ranks(document).values()), [0, 1, 2])
        document["edges"] = [
            {"id": "e", "from": ids[0], "to": ids[1], "kind": "call", "delta": "added",
             "files": [source("a.py", 1)]}
        ]
        ranks = build.node_ranks(document)
        self.assertLess(ranks[ids[0]], ranks[ids[1]])
        document["layout"] = {"rank": {ids[2]: 5}}
        self.assertEqual(build.node_ranks(document)[ids[2]], 5)

    def test_audit_problems_carry_a_fix_instruction(self) -> None:
        cases = {
            'text crosses its box: node a "x"': "shorten the text, or move it to the summary",
            'label sits on a node: edge e "x"': "drop the edge label or move its text to the edge summary",
            'label sits on a node: message m "x"': "shorten the message label",
            'labels overlap: edge e "x" and node n "y"': "drop the edge label",
            "default view fits only at 40 percent zoom": "cut nodes from the default view",
            "focus covers 90 percent of the view": "focus fewer elements or use a narrower view",
            "focus selects nothing visible": "focus an element",
            'text could not be measured: node a "x"': "interactive browser check",
        }
        for problem, expected in cases.items():
            self.assertIn(expected, build.problem_hint(problem), problem)
        self.assertEqual(build.problem_hint("something else"), "")

    def test_format_audit_passes_in_one_line(self) -> None:
        result = {
            "ok": True,
            "views": [{"id": "a", "problems": []}, {"id": "b", "problems": []}],
            "steps": [{"id": "s", "problems": []}],
        }
        status, lines = build.format_audit(result)
        self.assertEqual(status, 0)
        self.assertEqual(
            lines, ["Audit passed: 2 views and 1 walkthrough steps, no problems."]
        )

    def test_format_audit_lists_one_line_per_problem(self) -> None:
        result = {
            "views": [
                {"id": "overview", "problems": ['text crosses its box: node q "Long"']}
            ],
            "steps": [{"id": "first", "problems": ["focus selects nothing visible"]}],
        }
        status, lines = build.format_audit(result)
        self.assertEqual(status, build.EXIT_PROBLEMS)
        self.assertEqual(
            lines,
            [
                'view overview: text crosses its box: node q "Long". '
                "Fix: shorten the text, or move it to the summary",
                "step first: focus selects nothing visible. "
                "Fix: focus an element that the step's view shows",
                "Audit found 2 problems.",
            ],
        )

    def test_format_audit_rejects_unexpected_shapes(self) -> None:
        for result in (None, [], {"views": "x"}):
            status, lines = build.format_audit(result)
            self.assertEqual(status, build.EXIT_AUDIT_NOT_RUN)
            self.assertTrue(lines[0].startswith("Audit did not run"))

    def test_extract_audit_result_unescapes_and_rejects_errors(self) -> None:
        dom = '<pre id="%s">{&quot;views&quot;:[]}</pre>' % build.AUDIT_RESULT_ID
        self.assertEqual(build.extract_audit_result(dom), {"views": []})
        with self.assertRaises(ValueError):
            build.extract_audit_result("<html></html>")
        with self.assertRaises(ValueError):
            build.extract_audit_result(
                '<pre id="%s">ERROR TypeError</pre>' % build.AUDIT_RESULT_ID
            )

    def test_find_browser_honors_overrides_and_reports_absence(self) -> None:
        with mock.patch.dict(os.environ, {build.BROWSER_ENV: sys.executable}):
            path, _ = build.find_browser(None)
            self.assertIsNotNone(path)
        with mock.patch.dict(os.environ, {build.BROWSER_ENV: "/no/such/browser"}):
            path, reason = build.find_browser(None)
            self.assertIsNone(path)
            self.assertIn(build.BROWSER_ENV, reason)
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(
            build.shutil, "which", return_value=None
        ), mock.patch.object(build.os.path, "isfile", return_value=False):
            path, reason = build.find_browser(None)
            self.assertIsNone(path)
            self.assertIn("no Chrome, Chromium, or Edge found", reason)

    def test_cli_audit_without_a_browser_exits_4_and_never_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            graph_path = root / "graph.json"
            output_path = root / "page.html"
            graph_path.write_text(json.dumps(minimal_document()), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(MODULE_PATH),
                    str(graph_path),
                    str(output_path),
                    "--audit",
                    "--browser",
                    str(root / "missing-browser"),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertTrue(output_path.exists())
        self.assertEqual(result.returncode, build.EXIT_AUDIT_NOT_RUN)
        self.assertIn("Audit did not run", result.stdout)
        self.assertNotIn("Audit passed", result.stdout)

    def test_cli_audit_rejects_check_and_validation_failures(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            graph_path = root / "graph.json"
            graph_path.write_text(json.dumps(minimal_document()), encoding="utf-8")
            both = subprocess.run(
                [sys.executable, str(MODULE_PATH), str(graph_path), "--check", "--audit"],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(both.returncode, 2)
            graph_path.write_text("{}", encoding="utf-8")
            invalid = subprocess.run(
                [
                    sys.executable,
                    str(MODULE_PATH),
                    str(graph_path),
                    str(root / "page.html"),
                    "--audit",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(invalid.returncode, 1)

    @unittest.skipUnless(build.find_browser(None)[0], "no Chromium-family browser")
    def test_audit_end_to_end_matches_the_interactive_audit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            plain = root / "plain.html"
            audited = root / "audited.html"
            command = [sys.executable, str(MODULE_PATH), str(FIXTURE)]
            subprocess.run(command + [str(plain)], check=True, capture_output=True)
            good = subprocess.run(
                command + [str(audited), "--audit"],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(plain.read_bytes(), audited.read_bytes())
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
            self.assertIn("Audit passed", good.stdout)

            document = json.loads(FIXTURE.read_text(encoding="utf-8"))
            document["nodes"][0]["label"] = "UntrustedProductEditResponseNormalizer"
            graph_path = root / "bad.json"
            graph_path.write_text(json.dumps(document), encoding="utf-8")
            bad = subprocess.run(
                [
                    sys.executable,
                    str(MODULE_PATH),
                    str(graph_path),
                    str(root / "bad.html"),
                    "--audit",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(bad.returncode, build.EXIT_PROBLEMS, bad.stdout)
            self.assertIn("text crosses its box", bad.stdout)
            self.assertIn("Audit found", bad.stdout)

    def test_edges_accept_a_bounded_prose_summary(self) -> None:
        def set_summary(value):
            def mutate(document):
                document["edges"][0]["summary"] = value

            return mutate

        self.assertEqual(errors_for(set_summary("Queues the work.")), [])
        self.assertTrue(
            any("edges[0].summary" in e for e in errors_for(set_summary("x" * 321)))
        )
        self.assertEqual(errors_for(set_summary("x" * 320)), [])
        self.assertTrue(
            any("edges[0].summary" in e for e in errors_for(set_summary("a \u2014 b")))
        )

    def test_walkthrough_allows_nine_steps_and_warns_above_seven(self) -> None:
        document = minimal_document()
        template = document["walkthrough"]["steps"][0]
        document["walkthrough"]["steps"] = [
            dict(template, id=f"s{index}") for index in range(9)
        ]
        self.assertEqual(build.validate(document), [])
        warnings = build.budget_warnings(document)
        self.assertEqual(len(warnings), 1)
        self.assertIn("$.walkthrough.steps: 9 walkthrough steps; the target is at most 7", warnings[0])
        document["walkthrough"]["steps"] = document["walkthrough"]["steps"][:7]
        self.assertEqual(build.budget_warnings(document), [])
        document["walkthrough"]["steps"].extend(
            dict(template, id=f"t{index}") for index in range(3)
        )
        self.assertTrue(any("between 2 and 9" in e for e in build.validate(document)))

    def test_comprehension_warns_about_missing_text_only(self) -> None:
        document = minimal_document()
        warnings = build.comprehension_warnings(document)
        changed = [
            index
            for index, node in enumerate(document["nodes"])
            if node["delta"] != "unchanged" and not node.get("summary")
        ]
        self.assertTrue(changed)
        for index in changed:
            self.assertTrue(
                any(f"$.nodes[{index}]" in w and "no summary" in w for w in warnings)
            )
        self.assertTrue(any("$.views[0]" in w for w in warnings))
        self.assertFalse(any("$.edges" in w for w in warnings))
        self.assertFalse(any("$.walkthrough" in w for w in warnings))

        for lane in document["lanes"]:
            lane["subtitle"] = "Where it runs"
        for node in document["nodes"]:
            node["summary"] = "What it does."
        for view in document["views"]:
            view["summary"] = "Why this view exists."
        self.assertEqual(build.comprehension_warnings(document), [])

    def test_comprehension_warns_about_unexplained_changed_edges(self) -> None:
        document = minimal_document()
        edge = document["edges"][0]
        del edge["label"]
        self.assertTrue(
            any("$.edges[0]" in w for w in build.comprehension_warnings(document))
        )
        edge["summary"] = "Hands the request to the queue."
        self.assertFalse(
            any("$.edges[0]" in w for w in build.comprehension_warnings(document))
        )
        edge["delta"] = "unchanged"
        del edge["summary"]
        self.assertFalse(
            any("$.edges[0]" in w for w in build.comprehension_warnings(document))
        )

    def test_comprehension_warns_when_a_complex_graph_has_no_walkthrough(self) -> None:
        document = minimal_document()
        del document["walkthrough"]
        self.assertTrue(
            any("$.walkthrough" in w for w in build.comprehension_warnings(document))
        )
        document["views"] = document["views"][:1]
        document["flows"] = []
        self.assertFalse(
            any("$.walkthrough" in w for w in build.comprehension_warnings(document))
        )

    def test_template_walkthrough_and_inspector_behavior(self) -> None:
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertNotIn("No additional summary", template)
        self.assertIn("els.inspectorSummary.hidden = !summaryText", template)
        self.assertNotIn("text-overflow: ellipsis; white-space: nowrap; }\n.walk-rail", template)
        self.assertNotIn("}, 5000);", template)
        self.assertIn("Math.max(5000, Math.min(20000, 3000 + textLength * 50))", template)
        self.assertIn("title: name", template)
        self.assertIn("'Step ' + (index + 1) + ': ' + step.heading", template)

    def test_reference_example_validates_without_warnings(self) -> None:
        import re

        text = GRAPH_FORMAT.read_text(encoding="utf-8")
        document = json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))
        self.assertEqual(build.validate(document), [])
        self.assertEqual(
            build.fit_warnings(document)
            + build.budget_warnings(document)
            + build.edge_label_collisions(document)
            + build.comprehension_warnings(document),
            [],
        )

    def test_template_exposes_the_layout_audit(self) -> None:
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("window.prExplainerAudit = auditLayout;", template)

    def test_fixture_text_fits_the_box(self) -> None:
        document = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(build.fit_warnings(document), [])


if __name__ == "__main__":
    unittest.main()
