"""Local checks of the inert template. No GitHub requests or engine executions."""
from __future__ import annotations

import contextlib
import fnmatch
import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "gen2-private-storage.yml.template"
SCOPE = json.loads((HERE / "scope.json").read_bytes())
WORKFLOW = yaml.load(TEMPLATE.read_bytes(), Loader=yaml.BaseLoader)
JOB = WORKFLOW["jobs"]["recover"]
RULES = WORKFLOW["on"]["pull_request"]["paths"]
# Never execute an edited block before it has had a fresh review.
REVIEWED = "dcbfbf837eb26e87f67eb3ec7e2ad9a6589df97ca72a41b7c91f93c683428db3"


def matches(path, rules):
    """Only literal paths, single-segment stars and terminal directory trees."""
    for rule in rules:
        if rule.endswith("/**"):
            if path.startswith(rule[:-2]):
                return True
        elif path.count("/") == rule.count("/") and fnmatch.fnmatchcase(path, rule):
            return True
    return False


class Proposal(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(hashlib.sha256(TEMPLATE.read_text(encoding="utf-8").encode()).hexdigest(), SCOPE["template_sha256"])
        self.assertEqual(set(WORKFLOW["on"]), {"pull_request", "workflow_dispatch"})
        self.assertEqual(set(WORKFLOW["on"]["pull_request"]["types"]),
                         {"opened", "synchronize", "reopened", "ready_for_review"})
        self.assertEqual(set(WORKFLOW["jobs"]), {"recover"})
        self.assertNotIn("secrets.", TEMPLATE.read_text())
        self.assertNotIn("continue-on-error", JOB)
        self.assertEqual(WORKFLOW["permissions"], {"contents": "read"})
        self.assertEqual(JOB["if"], "github.event_name != 'pull_request' || github.event.pull_request.draft == false")
        self.assertEqual(JOB["strategy"]["fail-fast"], "false")
        self.assertEqual({m["os"] for m in JOB["strategy"]["matrix"]["include"]}, {"ubuntu-24.04", "windows-2022"})
        self.assertEqual(JOB["steps"][0]["with"]["persist-credentials"], "false")
        self.assertIn("--require-hashes", JOB["steps"][2]["run"])
        for step in JOB["steps"]:
            self.assertNotIn("continue-on-error", step)
            if "uses" in step:
                self.assertRegex(step["uses"], r"^actions/(checkout|setup-python)@[a-f0-9]{40}$")

    def test_direct_edits_and_removal_of_each_positive_rule(self):
        self.assertEqual(len(RULES), len(set(RULES)))
        inputs = set(SCOPE["scope"]["witnesses"])
        self.assertTrue(all(matches(path, RULES) for path in inputs))
        for rule in RULES:
            remaining = [r for r in RULES if r != rule]
            self.assertTrue(any(not matches(path, remaining) for path in inputs), rule)

    def test_snapshot(self):
        ids = json.loads((HERE.parent / "roster.json").read_bytes())
        self.assertEqual(len(ids), 126)
        self.assertEqual(len(set(ids)), 126)
        digest = hashlib.sha256(("\n".join(ids) + "\n").encode()).hexdigest()
        self.assertEqual(digest, SCOPE["roster"]["sha256_lf_terminated"])
        records = json.loads((HERE.parent / "paths.json").read_bytes())["prs"]
        self.assertEqual(len(records), 23)
        self.assertTrue(all(r["draft"] for r in records))
        replay = {str(r["n"]): sorted(path for path, _ in r["files"] if matches(path, RULES)) for r in records}
        self.assertEqual(replay, SCOPE["deltas"]["matching_paths"])
        self.assertEqual({n for n, hits in replay.items() if not hits}, {"2197", "2203", "2209"})

    def simulate(self, fault):
        """Feed synthetic hook events into the reviewed Python block, without running storage tests."""
        code = JOB["steps"][-1]["run"]
        self.assertEqual(hashlib.sha256(code.encode()).hexdigest(), REVIEWED)
        nodes = json.loads((HERE.parent / "roster.json").read_bytes())
        modules = list(dict.fromkeys(node.split("::")[0] for node in nodes))
        sha = SCOPE["roster"]["selection_checkout"]
        state = {"checkouts": 0}

        def git(args, **kwargs):
            if args == ["git", "rev-parse", "HEAD"]:
                state["checkouts"] += 1
                return "other" if fault == "head" and state["checkouts"] == 2 else sha
            self.assertEqual(args, ["git", "status", "--porcelain", "--untracked-files=normal"])
            return b"modified" if fault == "dirty" and state["checkouts"] == 2 else b""

        def run(args, plugins):
            self.assertEqual(args, ["-o", "addopts=", "-v", "--tb=short", *modules])
            audit, = plugins
            if fault == "omitted":
                nodes.pop()
            if fault == "substituted":
                nodes[1] = nodes[0]
            if fault == "reordered":
                nodes.reverse()
            audit.pytest_collection_finish(SimpleNamespace(items=[SimpleNamespace(nodeid=n) for n in nodes]))
            if fault == "deselected":
                audit.pytest_deselected(["hidden"])
            if fault == "http":
                with self.assertRaises(RuntimeError):
                    audit.local_http("http.client.connect", (None, "example.invalid", 443))
            for index, node in enumerate(nodes):
                for phase in ("setup", "call", "teardown"):
                    if index == 0 and fault == phase:
                        continue
                    report = SimpleNamespace(when=phase, nodeid=node, passed=index != 0 or fault != "skip")
                    if index == 0 and fault == "xpass":
                        report.wasxfail = "unexpected"
                    audit.pytest_runtest_logreport(report)
            return int(fault == "pytest")

        env = {"GITHUB_SHA": sha, "GITHUB_ACTIONS": "true"}
        if fault == "credential":
            env["SQUASH_DRIVE_ACCESS_TOKEN"] = "synthetic"
        if fault == "selection_override":
            env["PYTEST_ADDOPTS"] = "-k shallow"
        found = [Path(m) for m in modules]
        if fault == "missing":
            found.pop()
        if fault == "extra":
            found.append(Path("new_module.py"))
        stubs = {"pytest": SimpleNamespace(main=run),
                 "tools.phase8_budget": SimpleNamespace(scenarios=lambda: {"ok": fault != "projection"})}
        with (
            tempfile.TemporaryDirectory(dir=HERE) as folder,
            patch.dict(os.environ, env, clear=True),
            patch.dict(sys.modules, stubs),
            patch.object(subprocess, "check_output", git),
            patch.object(Path, "glob", return_value=found),
            patch.object(Path, "read_bytes", return_value=b'{"ok":true}'),
            patch.object(sys, "addaudithook"),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            script = Path(folder) / "reviewed.py"
            script.write_text(code, encoding="utf-8")
            runpy.run_path(str(script), run_name="__main__")
        self.assertEqual(state["checkouts"], 2)

    def test_result_controls(self):
        self.simulate(None)
        for fault in ("head", "dirty", "credential", "selection_override", "missing", "extra", "omitted", "substituted",
                      "reordered", "deselected", "setup", "call", "teardown", "skip", "xpass", "http",
                      "pytest", "projection"):
            with self.subTest(fault=fault):
                with self.assertRaises(SystemExit) as rejected:
                    self.simulate(fault)
                self.assertTrue(rejected.exception.code)


if __name__ == "__main__":
    unittest.main()
