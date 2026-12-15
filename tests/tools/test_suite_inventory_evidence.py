"""Offline inventory identity, timing, retention and archive verification."""

import json
import os
import subprocess
from hashlib import sha256

import pytest

from tools.suite_inventory.__main__ import (
    VERSION,
    checkout,
    read_review,
    show,
    write,
)
from tools.suite_inventory.catalog import (
    CLASSES,
    RETAIN,
    CaseIndex,
)
from tools.suite_inventory.evidence import (
    attach_durations,
    estimate_for,
    observations,
)
from tools.suite_inventory.paths import Workspace, read_json

pytestmark = pytest.mark.pr_critical


def test_scheduler_weights_require_matching_schema_and_order_when_available():
    ids = ["test.py::one", "test.py::two[č]"]
    digest = sha256(json.dumps(ids, ensure_ascii=True, separators=(",", ":")).encode("ascii")).hexdigest()
    current = {"schema_version": 2, "measurements": {"test.py": [2, 4.5, digest]}}
    old = {"schema_version": 1, "measurements": {"test.py": [2, 3.5]}}
    assert estimate_for(old, "test.py", ids) == (2, 3.5)
    assert estimate_for(current, "test.py", ids) == (2, 4.5)
    assert estimate_for(current, "test.py", ids[::-1]) == (2, None)
    assert estimate_for(current, "test.py", ids[:1]) == (2, None)
    with pytest.raises(ValueError, match="Unknown estimate"):
        estimate_for({**old, "schema_version": 2}, "test.py", ids)


def timing_repository(tmp_path, monkeypatch, module):
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)

    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.email=tests@example.invalid",
                "-c",
                "user.name=Tests",
                *args,
            ],
            cwd=tmp_path,
            text=True,
        ).strip()

    git("init", "--quiet")
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "fast_ci_observed_module_seconds.json").write_text(
        json.dumps(
            {
                "measurements": {module: [1, 900]},
                "source_run": 123,
            }
        ),
        encoding="utf-8",
    )
    git("add", "tools")
    git("commit", "-qm", "observed checkout")
    return git


def reject_changed_observations(tmp_path, evidence, critical, record):
    module, nodes = next(iter(critical.items()))
    for changes in (
        {"nodeids": nodes[::-1]},
        {"nodeids": nodes[:1]},
        {"nodeids": nodes + nodes},
        {"phase_seconds": -1},
        {"phase_seconds": True},
        {"phase_seconds": float("inf")},
    ):
        changed = {**evidence["modules"][module], **changes}
        with pytest.raises(ValueError, match="Different nodes"):
            observations(tmp_path, record({**evidence, "modules": {module: changed}}), critical)
    with pytest.raises(ValueError, match="Incomplete"):
        observations(tmp_path, record({**evidence, "modules": {}}), critical)
    with pytest.raises(ValueError, match="tree mismatch"):
        observations(tmp_path, record({**evidence, "tree": "0" * 40}), critical)
    with pytest.raises(ValueError, match="Invalid run"):
        observations(tmp_path, record({**evidence, "checkout": "HEAD"}), critical)
    with pytest.raises(ValueError, match="identify a commit"):
        observations(tmp_path, record({**evidence, "checkout": evidence["tree"]}), critical)


def check_hidden_edits(tmp_path, git, path):
    clean = checkout(tmp_path)
    original = path.read_bytes()
    for flag in ("skip-worktree", "assume-unchanged"):
        git("update-index", "--" + flag, "input.json")
        path.write_bytes(b"{}")
        assert not git("status", "--porcelain")
        with pytest.raises(ValueError, match="hidden Git index"):
            checkout(tmp_path)
        path.write_bytes(original)
        git("update-index", "--no-" + flag, "input.json")
        assert checkout(tmp_path) == clean


def test_time_join_requires_tree_and_complete_ordered_ids_and_keeps_costs_separate(tmp_path, monkeypatch):
    module = "tests/test_contract.py"
    nodes = [module + "::test_a", module + "::test_b"]
    critical = {module: nodes}
    git = timing_repository(tmp_path, monkeypatch, module)
    previous = checkout(tmp_path)
    git("commit", "--allow-empty", "-qm", "same source tree")
    current = checkout(tmp_path)
    assert previous["sha"] != current["sha"]
    evidence = {
        "run_id": 1,
        "tree": previous["tree"],
        "checkout": previous["sha"],
        "modules": {module: {"nodeids": nodes, "phase_seconds": 9.5}},
    }
    path = tmp_path / "input.json"

    def record(data):
        path.write_text(json.dumps(data), encoding="utf-8")
        return read_json(tmp_path, path)

    modules = {module: {}}
    metadata = attach_durations(tmp_path, modules, critical, record(evidence))
    assert metadata["observation"]["checkout"] == previous["sha"]
    assert modules[module]["critical_seconds"] == {
        "observed_phases": 9.5,
        "estimated_phases": None,
        "estimate_case_count": 1,
    }
    reject_changed_observations(tmp_path, evidence, critical, record)
    git("config", "status.showUntrackedFiles", "no")
    assert not git("status", "--porcelain")
    with pytest.raises(ValueError, match="clean checkout"):
        checkout(tmp_path)
    record(evidence)
    git("add", "input.json")
    git("commit", "-qm", "different source tree")
    with pytest.raises(ValueError, match="tree mismatch"):
        observations(tmp_path, read_json(tmp_path, path), critical)
    clean = checkout(tmp_path)
    assert clean["tree"] != previous["tree"]
    check_hidden_edits(tmp_path, git, path)


def test_annotations_are_revision_bound_and_cannot_recommend_retirement(tmp_path):
    source = tmp_path / "review.json"
    revision = {"sha": "x", "tree": "y"}
    path = "tests/test_current.py"

    def review(role):
        source.write_text(
            json.dumps(
                {
                    "revision": revision,
                    "records": {path: {"roles": role, "keep": "contract"}},
                }
            ),
            encoding="utf-8",
        )
        return read_json(tmp_path, source)

    with pytest.raises(ValueError, match="different source revision"):
        read_review(review("A"), {**revision, "sha": "old"}, {path: {}}, {})
    with pytest.raises(ValueError, match="invalid classification"):
        read_review(review("G"), revision, {path: {}}, {})
    graph = {path: {"imports": ["src/beta_engine/infrastructure/db/saved_v2_store.py"]}}
    with pytest.raises(ValueError, match="legacy compatibility"):
        read_review(review("A"), revision, graph, {})
    assert read_review(review("C"), revision, graph, {})[path]["roles"] == "C"
    with pytest.raises(ValueError, match="Unknown reviewed path"):
        read_review(review("C"), revision, {}, {})
    source.write_text('{"run": 1, "run": 2}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate evidence"):
        read_json(tmp_path, source)


def test_archive_rejects_tampering_and_retains_uncertain_paths(tmp_path):
    path = "scripts/manual.py"
    other = "web/unknown.mjs"
    graph = {path: {"imports": []}, other: {"imports": []}}
    modules = CaseIndex({}, {}).build_modules(graph, {}, {"calendar_plan": {}}, {})
    assert modules[other]["roles"] == ["U"]
    assert modules[other]["recommendation"] == "retain"
    data = {
        "schema": VERSION,
        "revision": {"sha": "a", "tree": "b"},
        "classes": CLASSES,
        "retention_basis": RETAIN,
        "workflows": {},
        "modules": modules,
        "graph": graph,
        "runtime": {},
        "timings": {},
        "fixtures": {},
        "overlap": {"uncollected_definitions": [], "repeated_bodies": {}},
    }
    workspace = Workspace(tmp_path)
    output = workspace.scratch / "report"
    write(data, output, workspace=workspace)
    assert show(output, path, workspace=workspace)["module"]["kind"] == "support or driver"
    with pytest.raises(FileExistsError):
        write(data, output, workspace=workspace)
    report = output / "summary.json"
    report.write_text(
        json.dumps({**read_json(workspace.scratch, report), "json_sha256": "0" * 64}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="digest"):
        show(output, path, workspace=workspace)
