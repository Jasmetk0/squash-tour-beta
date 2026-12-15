"""Offline inventory safety. These assertions confer no authority to narrow CI."""

import json
import os
import subprocess
import sys
from argparse import Namespace
from hashlib import sha256
from pathlib import Path

import pytest

from tools.suite_inventory.__main__ import (
    VERSION,
    case_details,
    check_frontend_tools,
    checkout,
    create,
    main,
    read_review,
    shell_references,
    show,
    write,
)
from tools.suite_inventory.catalog import (
    CLASSES,
    RETAIN,
    CaseIndex,
    build_modules,
    collection_sites,
    critical_nodes,
    index_pytest,
    index_vitest,
    module_cases,
    overlap,
    role_evidence,
    technology_hints,
)
from tools.suite_inventory.collect import Collection, requested_names
from tools.suite_inventory.evidence import (
    attach_durations,
    estimate_for,
    observations,
)
from tools.suite_inventory.paths import Workspace, read_json
from tools.suite_inventory.sources import Modules, closure, python_facts, web_facts
from tools.suite_inventory.workflows import (
    command_index,
    commands,
    describe_workflow,
    kind,
    watches,
)

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]


def test_python_edges_are_distinct_from_weak_and_runtime_references(tmp_path):
    path = "tests/test_native.py"
    source = tmp_path / path
    source.parent.mkdir()
    source.write_text(
        "from .helper import wrapper as helper\n"
        "from beta_engine import shared\n"
        "from beta_engine.absent import missing\n"
        "from importlib import import_module\n"
        "def test_real(request):\n"
        "    import_module('tools.dynamic')\n"
        "    import_module(variable)\n"
        "    request.getfixturevalue(storage)\n"
        "    config = ROOT / 'config' / 'case.json'\n"
        "    warning = 'alternate.py'\n"
        "    with pytest.raises(ValueError):\n"
        "        assert shared.real(helper())\n",
        encoding="utf-8",
    )
    paths = {
        path,
        "tests/helper.py",
        "src/beta_engine/shared.py",
        "config/case.json",
        "tools/dynamic.py",
        "scripts/alternate.py",
    }
    facts = python_facts(tmp_path, path, Modules(paths))
    assert facts["imports"] == ["src/beta_engine/shared.py", "tests/helper.py"]
    assert facts["references"] == ["config/case.json"]
    assert facts["possible_files"] == ["scripts/alternate.py"]
    assert facts["unresolved"] == ["beta_engine.absent"]
    assert facts["module_literals"] == ["tools/dynamic.py"]
    assert ["import_module", 7, ""] in facts["dynamic"]
    assert ["getfixturevalue", 8, ""] in facts["dynamic"]
    body = facts["contracts"]["test_real"]
    assert body["assertions"] == [12]
    assert body["raises"] == [11]
    assert body["possible_callees"] == [
        "src/beta_engine/shared.py::real",
        "tests/helper.py::wrapper",
    ]


def test_cycle_does_not_inflate_gen2_role_or_turn_weak_edges_into_imports():
    api = "src/beta_engine/main.py"
    gen2 = "src/beta_engine/experiment_gen2/runtime_l5.py"
    saved = "src/beta_engine/infrastructure/db/saved_v2_store.py"
    hypothetical = "tests/test_native_gen2.py"
    graph = {
        hypothetical: {"imports": [saved], "possible_files": [api]},
        saved: {"imports": [api]},
        api: {"imports": [gen2]},
        gen2: {"imports": [saved]},
    }
    assert closure(graph, hypothetical) == {api, gen2, saved}
    assert role_evidence(hypothetical, graph, set()) == {"C": [saved]}
    hints = technology_hints(graph[hypothetical], ["C"], "pytest")
    assert "Saved v2 persistence" in hints and "Gen II" not in hints
    graph[hypothetical]["references"] = [gen2, ".github/workflows/gen2-internal.yml"]
    assert set(role_evidence(hypothetical, graph, set())) == {"C", "F"}
    graph[hypothetical].pop("references")
    graph[hypothetical]["imports"] = [gen2]
    assert technology_hints(graph[hypothetical], ["A"], "pytest") == ["Gen II", "L5 or K-27 reference"]
    assert role_evidence(hypothetical, graph, {"long_season"}) == {
        "A": [gen2],
        "E": ["long_season"],
    }


def test_real_stock_opt_in_and_l5_have_separate_imports():
    path = "tests/api/test_saved_v2_long_seasons.py"
    wide = "tests/api/test_native_season_archive_wide.py"
    store = "src/beta_engine/infrastructure/db/saved_v2_store.py"
    l5 = "src/beta_engine/experiment_gen2/runtime_l5.py"
    l2 = "src/beta_engine/experiment_gen2/runtime_l2.py"
    index = Modules({path, wide, store, l5, l2})
    facts = python_facts(ROOT, path, index)
    assert set(facts["imports"]) == {wide, store}
    assert any(
        wide + "::test_two_closed_seasons_archive_compare_extend_and_restart" in call["targets"]
        for call in facts["test_calls"]
    )
    assert "A" not in role_evidence(path, {path: facts}, set())
    assert l2 in python_facts(ROOT, l5, index)["imports"]

    checker = "tools/gen2_controlled_bench/verify_evidence.py"
    facts = python_facts(ROOT, checker, Modules({checker, "tools/gen2_controlled_bench/matrix.py"}))
    assert not facts["contracts"]
    assert facts["unittest_declarations"]["EvidenceChecks.test_history_accumulator"]["raises"]
    row = module_cases(facts, [], [], checker)
    assert row["kind"] == "unittest declaration sites"
    assert all(c["definition"].startswith(checker + "::EvidenceChecks.test_") for c in row["cases"])


def test_dynamic_requests_are_candidates_only(request):
    def function(request, storage):
        if request:
            request.getfixturevalue("tmp_path")
        return request.getfixturevalue(storage)

    assert set(requested_names(function)) == {("parameter", "storage"), ("literal", "tmp_path")}
    names = Collection().possible_requests(request.node, [function], {"storage": "missing_provider"})
    assert names == {"tmp_path": "@_pytest.tmpdir::tmp_path", "missing_provider": "@unresolved"}


def test_restore_fstring_suffix_and_migration_helpers_remain_visible(tmp_path):
    path = "test_http.py"
    (tmp_path / path).write_text(
        'url = f"{base}/{revision}/restore"\n'
        'preview = f"{base}/{revision}/restore-preflight"\n'
        "_migrate()\n"
        "develop_and_recover()\n",
        encoding="utf-8",
    )
    graph = {path: python_facts(tmp_path, path, Modules({path}))}
    assert role_evidence(path, graph, set())["D"] == ["/restore", "/restore-preflight", "_migrate"]


def test_collected_identity_stays_with_adapter_and_distinct_fixture_paths():
    adapter = "tests/test_adapter.py"
    original = "tests/helper.py"
    outside = "tools/tests/test_other.py"
    body = {"body_sha256": "same"}
    graph = {
        adapter: {"imports": []},
        original: {"imports": [], "contracts": {"test_one": body, "test_old": body}},
        outside: {"imports": [], "contracts": {"test_two": body}},
    }
    a = {
        "id": adapter + "::test_one[p]",
        "definition": original + "::test_one",
        "fixtures": {"seed": "tests/conftest.py::seed", "request": "@request"},
        "possible_fixtures": {"variant": "tests/legacy.py::variant"},
        "marks": ["pr_critical"],
    }
    b = {
        "id": outside + "::test_two",
        "definition": outside + "::test_two",
        "fixtures": {},
        "marks": ["pr_critical"],
    }
    data = {"nodes": [a, b], "skipped_collectors": [], "calendar_plan": {"first": {"selectors": [a["id"]]}}}
    modules = index_pytest(data, graph, ["tests"])
    assert graph[adapter]["definitions"] == [original]
    assert graph[adapter]["fixtures"] == ["tests/conftest.py"]
    assert graph[adapter]["possible_fixtures"] == ["tests/legacy.py"]
    record = {
        "revision": {"sha": "abc"},
        "modules": {adapter: {"kind": "pytest", "cases": [a]}},
        "graph": graph,
        "fixtures": {"tests/conftest.py::seed": {"scope": "module"}},
        "calendar_plan": data["calendar_plan"],
    }
    query = case_details(record, a["id"])
    assert query["contract"] == body and query["providers"] == record["fixtures"]
    assert query["calendar_components"] == ["first"]
    with pytest.raises(ValueError, match="No collected case"):
        case_details(record, a["id"] + "-unknown")
    assert critical_nodes(modules, graph) == {adapter: [a["id"]]}
    report = overlap(graph, data)
    assert report["uncollected_definitions"] == [original + "::test_old"]
    assert report["repeated_bodies"] == {"same": [a["definition"], b["definition"]]}
    assert report["proven_redundant"] == []
    with pytest.raises(ValueError, match="Duplicate"):
        index_pytest({**data, "nodes": [a, a]}, graph, ["tests"])
    with pytest.raises(ValueError, match="Skipped collectors"):
        index_pytest({**data, "skipped_collectors": [outside]}, graph, ["tests"])
    with pytest.raises(ValueError, match="uncollected selectors"):
        index_pytest({**data, "nodes": [b]}, graph, ["tests"])


def test_web_mock_and_source_read_are_separate_evidence():
    path = "web/src/route.test.ts"
    tracked = {path, "web/src/route.tsx", "web/src/api/index.ts", "docs/manual.md"}
    record = {
        "edges": [
            ["import", "./route"],
            ["mock", "./api"],
            ["dynamic-import", "./absent"],
            ["import", "vitest"],
        ],
        "assertions": [8],
        "mocks": [3],
        "dynamic": [["import.meta.glob", 5]],
        "tests": [],
        "files": ["../docs/manual.md"],
    }
    facts = web_facts(path, record, Modules(tracked))
    assert facts["imports"] == ["web/src/route.tsx"]
    assert facts["mock_targets"] == ["web/src/api/index.ts"]
    assert facts["unresolved"] == ["./absent"]
    assert facts["references"] == ["docs/manual.md"]
    row = {
        "file": "/project/web/src/route.test.ts",
        "name": "route > one",
        "location": {"line": 7, "column": 1},
    }
    assert index_vitest([row], "/project/web", tracked)[path][0]["location"] == row["location"]
    collision = index_vitest([row, row], "/project/web", tracked)
    assert [case["ordinal"] for case in collision[path]] == [1, 2]
    record = {
        "revision": {"sha": "abc"},
        "modules": {path: {"kind": "vitest", "cases": collision[path]}},
        "graph": {path: facts},
    }
    assert case_details(record, path + "::2")["case"]["ordinal"] == 2
    with pytest.raises(ValueError, match="Missing Vitest"):
        index_vitest([{**row, "location": None}], "/project/web", tracked)
    with pytest.raises(ValueError, match="Untracked"):
        index_vitest([row], "/project/web", set())


def test_pr_paths_commands_and_dynamic_selection_are_independent():
    watched = "tests/api/test_a.py"
    invoked = "tests/api/test_b.py"
    other = "tests/api/test_c.py"
    paths = {watched, invoked, other}
    workflows = {
        "workflow": describe_workflow(
            """
name: Probe
on:
  pull_request:
    paths: ['tests/**/test_a.py', 'tests/a?.py']
jobs:
  backend:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        width: [52, 80]
    steps:
      - if: "matrix.width == 52"
        run: |
          echo tests/api/test_c.py
          python -m pytest tests/api/test_b.py -k subset
      - run: pytest -m "not long_season"
""",
            paths,
        )
    }
    watches_by_path = watches(workflows, paths)
    assert watches_by_path[watched] == {"workflow": ["tests/**/test_a.py"]}
    assert workflows["workflow"]["unindexed_paths"] == ["tests/a?.py"]
    assert not watches_by_path[invoked]
    assert command_index(workflows)[watched] == []
    assert command_index(workflows)[invoked][0]["kind"] == "pytest"
    assert command_index(workflows)[other][0]["kind"] == "reference"
    assert collection_sites(workflows)[0]["step"] == 2
    job = workflows["workflow"]["jobs"]["backend"]
    assert job["strategy"]["matrix"]["width"] == ["52", "80"]
    assert job["steps"][0]["if"] == "matrix.width == 52"
    assert job["steps"][0]["commands"][0]["line"].endswith("-k subset")
    with pytest.raises(ValueError, match="Duplicate YAML"):
        describe_workflow("on: push\non: pull_request\njobs: {}", set())


def test_embedded_pytest_collection_is_separate_from_parameterized_selector_strings():
    path = "tests/test_legacy.py"
    run = (
        'case = "tests/test_legacy.py"\n'
        'subprocess.run([sys.executable, "-m", "pytest", "--collect-only", case])\n'
        "result = pytest.main([case])\n"
    )
    collect, actual, reference = commands(run, {}, {path})
    assert collect["kind"] == actual["kind"] == "embedded pytest"
    assert collect["collect_only_hint"] and not actual["collect_only_hint"]
    assert collect["paths"] == actual["paths"] == []
    assert reference["kind"] == "reference" and reference["paths"] == [path]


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
    modules = build_modules(graph, {}, {"calendar_plan": {}}, CaseIndex({}, {}), {})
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


def test_inventory_creation_rejects_nonlocal_paths_before_collection(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["inventory", "build", "--output", "../outside"])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2
    assert "outside the allowed directory" in capsys.readouterr().err
    project = tmp_path / "project"
    project.mkdir()
    workspace = Workspace(project)
    destination = Path("work/new")
    args = {"root": project, "output": destination, "review": None, "timings": None}
    for change in (
        {"root": tmp_path},
        {"root": Path("work/../work/source")},
        {"timings": project / "timing.json"},
        {"timings": Path("work/../timing.json")},
        {"review": workspace.committed / "summary.json"},
        {"output": tmp_path / "outside"},
        {"output": Path("work/../../outside")},
        {"output": Path("work/source/.git/objects/inventory")},
        {"output": Path("work/source/.GIT/new")},
        {"output": workspace.committed},
        {"output": workspace.scratch},
    ):
        with pytest.raises(ValueError):
            create(Namespace(**{**args, **change}), workspace)
    assert not workspace.scratch.exists()
    assert not (tmp_path / "outside").exists()
    clone = workspace.scratch / "source"
    clone.mkdir(parents=True)
    nested = Namespace(**{**args, "root": clone, "output": clone / "tests/new"})
    with pytest.raises(ValueError, match="outside the audited clone"):
        create(nested, workspace)
    assert not (clone / "tests").exists()


def test_committed_inputs_are_read_only_and_scratch_inputs_are_confined(tmp_path):
    workspace = Workspace(tmp_path)
    committed = workspace.committed
    committed.mkdir(parents=True)
    (committed / "review.json").write_text('{"records": {}}', encoding="utf-8")
    (committed / "summary.json").write_bytes(b"{}")
    (committed / "inventory.json.gz").write_bytes(b"data")
    assert workspace.load(committed) == ({}, b"data")
    assert workspace.review(committed / "review.json") == {"records": {}}
    with pytest.raises(ValueError, match="inside work/"):
        workspace.save(committed, b"tampered", b"{}")
    assert workspace.load(committed) == ({}, b"data")
    target = workspace.scratch / "nested/report"
    workspace.save(target, b"archive", b"{}")
    assert workspace.load(target.relative_to(tmp_path)) == ({}, b"archive")
    assert workspace.source(Path("work/nested")) == target.parent
    assert workspace.review(target / "summary.json") == {}
    assert workspace.timings(target / "summary.json") == {}
    with pytest.raises(ValueError, match="regular file"):
        workspace.review(target)
    with pytest.raises(ValueError, match="checkout directory"):
        workspace.source(target / "summary.json")


def test_symlinks_and_special_files_are_rejected_before_io(tmp_path):
    workspace = Workspace(tmp_path)
    scratch = workspace.scratch
    scratch.mkdir()
    (scratch / "web").mkdir()
    with pytest.raises(ValueError, match="regular file"):
        workspace.timings(scratch / "web")
    with pytest.raises(ValueError, match="frontend dependencies"):
        check_frontend_tools(scratch)
    if hasattr(os, "mkfifo"):
        pipe = scratch / "pipe"
        os.mkfifo(pipe)
        with pytest.raises(ValueError, match="regular file"):
            workspace.timings(pipe)
    if os.name == "nt":
        return  # Unprivileged Windows cannot reliably create symbolic links.
    outside = tmp_path / "private"
    outside.mkdir()
    (scratch / "web/node_modules").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlinks"):
        check_frontend_tools(scratch)
    original = outside / "evidence.json"
    original.write_bytes(b"{}")
    linked = scratch / "linked"
    linked.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlinks"):
        workspace.save(linked / "nested", b"invalid", b"invalid")
    assert not (outside / "nested").exists()
    with pytest.raises(ValueError, match="symlinks"):
        workspace.source(linked)
    source = scratch / "input.json"
    source.symlink_to(original)
    with pytest.raises(ValueError, match="symlinks"):
        workspace.timings(source)
    (scratch / "summary.json").write_bytes(b"{}")
    report = scratch / "report"
    report.mkdir()
    (report / "summary.json").symlink_to(scratch / "summary.json")
    with pytest.raises(ValueError, match="symlinks"):
        workspace.load(report)


def test_literal_shell_suffixes_and_workflow_command_precedence():
    assert shell_references("python tools/a.b.py --file=tool.mjs.old " + "x" * 4096) == {"a.b.py", "tool.mjs"}
    assert kind("pytest tests") == "pytest"
    assert kind("echo pytest tests") is None
    assert kind("if python3 -m pytest tests") == "pytest"
    assert kind("python -m pytest.main([])") == "embedded pytest"
    assert kind("node --test scripts/test.mjs") == "node:test"
    steps = describe_workflow(
        "on: push\njobs:\n  probe:\n    steps:\n      - run: |\n"
        "          if true\n          foo*)\n          if SECRET\n          python -m pytest tests\n",
        set(),
    )
    assert steps["jobs"]["probe"]["steps"][0]["guard_hints"] == ["if true", "foo*)"]
