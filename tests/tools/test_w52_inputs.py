"""Fail closed on omissions from the supplemental W52 fixture checks."""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from tools import run_w52_inputs as w52

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]


WORKFLOW = ".github/workflows/prealpha-w52-shared-input.yml"
CLEAN = """test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
git diff --exit-code HEAD -- .
"""
INSTALL = """python -m pip install --only-binary=:all: --require-hashes -r .github/requirements/fast-ci-linux.lock.txt
python -m pip check
"""
QA = "python -m pytest -o addopts= -q --maxfail=1 tests/tools/test_w52_inputs.py"
RUN = """test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test -n "$RUNNER_TEMP"
test "$TMPDIR" = "$RUNNER_TEMP"
cd -- "$RUNNER_TEMP"
python -P -m tools.run_w52_inputs
"""


@pytest.fixture
def workflow():
    return yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)


def require_commands(job):
    assert job["if"] == "github.event_name != 'pull_request' || github.event.pull_request.draft == false"
    assert set(job) == {"name", "runs-on", "if", "steps", "timeout-minutes"}
    assert job["runs-on"] == "ubuntu-latest"
    steps = [step for step in job["steps"] if step.get("run") in (QA, RUN)]
    assert [step["run"] for step in steps] == [QA, RUN]
    for step in steps:
        assert set(step) == {"name", "run", "env"}
    assert steps[0]["env"] == {"PYTHONPATH": "src:."}
    assert steps[1]["env"] == {
        "PYTHONPATH": "${{ github.workspace }}/src:${{ github.workspace }}:${{ github.workspace }}/tests/api",
        "TMPDIR": "${{ runner.temp }}",
        "TEST_TELEMETRY_PR_HEAD": "${{ github.event.pull_request.head.sha || github.sha }}",
    }


def require_setup(steps):
    checkout, python, install = steps[:3]
    assert checkout == {
        "uses": "actions/checkout@11d5960a326750d5838078e36cf38b85af677262",
        "with": {"persist-credentials": "false"},
    }
    assert python == {
        "uses": "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065",
        "with": {
            "python-version": "3.11",
            "cache": "pip",
            "cache-dependency-path": ".github/requirements/fast-ci-linux.lock.txt",
        },
    }
    assert set(install) == {"name", "run"}
    assert install["run"] == INSTALL


def require_evidence(steps):
    assert len(steps) == 7
    require_setup(steps)
    assert [s.get("run") for s in steps[3:5]] == [QA, RUN]
    clean, upload = steps[-2:]
    assert set(clean) == {"name", "if", "run"}
    assert clean["if"] == "always()"
    assert clean["run"] == CLEAN
    assert upload["if"] == "success()"
    assert set(upload) == {"name", "if", "uses", "with"}
    assert upload["uses"] == "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02"
    args = upload["with"]
    assert set(args) == {"name", "path", "if-no-files-found", "retention-days"}
    assert args["retention-days"] == "7"
    assert args["if-no-files-found"] == "error"
    assert args["path"] == "${{ runner.temp }}/w52-evidence/"
    assert args["name"] == "w52-input-${{ github.run_id }}-${{ github.run_attempt }}"


def test_w52_gate_covers_the_providers_and_runs_the_two_whole_modules(workflow):
    events = workflow["on"]
    assert set(events) == {"pull_request", "workflow_dispatch"}
    assert set(events["pull_request"]) == {"types", "paths"}
    assert events["pull_request"]["types"] == ["opened", "synchronize", "reopened", "ready_for_review"]
    assert workflow["permissions"] == {"contents": "read"}
    paths = set(events["pull_request"]["paths"])
    assert {
        WORKFLOW, "tests/api/conftest.py", "tests/api/test_calendar_global_slots.py",
        "config/world_packages/official_fax_world/**",
        "pyproject.toml",
        "tests/__init__.py",
        "tests/api/test_admin_player_health_api.py",
        "tests/api/test_calendar_continuation_flow.py",
        "tests/api/test_calendar_health_edit.py",
        "tests/api/test_calendar_initial_health.py",
        "tests/api/test_calendar_initial_world_adoption.py",
        "tests/api/test_calendar_opening_knockout_flow.py",
        "tests/api/test_calendar_population_sporting_checkpoint.py",
        "tests/api/test_calendar_sporting_week_flow.py",
        "tests/api/test_calendar_standalone_match_flow.py",
        "tests/api/test_player_generation_calendar_gate.py",
        "tests/application/test_run_package_review_acceptance.py",
        "tests/support/__init__.py",
        "tests/support/fax_reference.py",
        "tests/support/sqlite_seed.py", "tests/api/test_checkpoint_decode_cpu_reuse.py",
        "tests/api/test_calendar_tour_flow.py", "tests/api/test_saved_revision_history_api.py",
        "tests/api/test_native_long_run_cold_lineage.py",
        "tools/pytest_telemetry.py", "tools/run_w52_inputs.py", "tools/w52_inputs.json",
        "tests/conftest.py", "tests/tools/test_w52_inputs.py", ".github/requirements/fast-ci-linux.lock.txt",
    } == paths
    assert not {"defaults", "env"} & set(workflow)
    assert set(workflow["jobs"]) == {"consumers"}
    require_commands(workflow["jobs"]["consumers"])
    require_evidence(workflow["jobs"]["consumers"]["steps"])


@pytest.mark.parametrize("key", ["permissions", "continue-on-error", "defaults", "env"])
def test_no_job_override_can_replace_read_only_or_required_execution(workflow, key):
    job = workflow["jobs"]["consumers"]
    job[key] = {"contents": "write"} if key == "permissions" else "override"
    with pytest.raises(AssertionError):
        require_commands(job)


@pytest.mark.parametrize("index", [-2, -1])
def test_missing_tracked_diff_or_missing_upload_is_rejected(workflow, index):
    steps = workflow["jobs"]["consumers"]["steps"]
    steps.pop(index)
    with pytest.raises(AssertionError):
        require_evidence(steps)


@pytest.mark.parametrize(("index", "change"), [
    (0, {"if": "false"}),
    (1, {"with": {"python-version": "3.12"}}),
    (2, {"continue-on-error": "true"}),
    (2, {"run": "python -m pip check"}),
    (2, {"run": INSTALL + RUN}),
    (-2, {"run": "git diff --exit-code HEAD -- ."}),
    (-1, {"if": "always()"}),
])
def test_setup_head_and_successful_run_are_required_for_evidence(workflow, index, change):
    steps = workflow["jobs"]["consumers"]["steps"]
    steps[index].update(change)
    with pytest.raises(AssertionError):
        require_evidence(steps)


def test_missing_artifact_cannot_be_downgraded_to_warning(workflow):
    steps = workflow["jobs"]["consumers"]["steps"]
    steps[-1]["with"]["if-no-files-found"] = "warn"
    with pytest.raises(AssertionError):
        require_evidence(steps)


@pytest.mark.parametrize("change", [
    {"if": "false"}, {"continue-on-error": "true"}, {"run": "echo " + RUN}, {"run": RUN + " || true"},
])
def test_a_disabled_or_masked_invocation_is_rejected(workflow, change):
    job = workflow["jobs"]["consumers"]
    target = next(step for step in job["steps"] if step.get("run") == RUN)
    target.update(change)
    with pytest.raises(AssertionError):
        require_commands(job)


def test_the_reviewed_w52_case_list():
    rows = w52.read_roster()
    assert [sum(node.startswith(module + "::") for node, _, _ in rows) for module in w52.MODULES] == [8, 38]
    assert sum(slots for _, slots, _ in rows) == 31
    assert sum(raw for _, _, raw in rows) == 23


@pytest.mark.parametrize("override", [
    "GLOBAL_SLOT_PREPARED_DATABASE", "GLOBAL_SLOT_CALENDAR", "BETA_ENGINE_NEW_RUN_SAVED_STORAGE",
])
def test_supplied_data_or_clock_never_count_as_a_fresh_w52_run(tmp_path, monkeypatch, override):
    monkeypatch.setenv(override, "")
    target = tmp_path / "evidence"
    with pytest.raises(ValueError, match="prepare its own input"):
        w52.run(target)
    assert not target.exists()


@pytest.mark.parametrize("name", ["PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_DEBUG_TEMPROOT"])
def test_inherited_overrides_cannot_mask_pytest_results(tmp_path, monkeypatch, name):
    monkeypatch.setenv(name, "--runxfail")
    with pytest.raises(ValueError, match="inherit pytest overrides"):
        w52.run(tmp_path / "evidence")


@pytest.mark.parametrize("name", list(w52.INPUTS))
def test_an_override_during_import_cannot_reach_the_input(monkeypatch, name):
    monkeypatch.setenv("BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "saved_v2")
    with pytest.raises(ValueError, match="prepare its own input"):
        w52.CheckInputs(ROOT).pytest_collection_finish(None)
    with pytest.raises(ValueError, match="prepare its own input"):
        w52.CheckInputs(ROOT).pytest_fixture_setup(SimpleNamespace(argname=name))


def test_even_a_late_runxfail_option_stops_collection(monkeypatch):
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_DEBUG_TEMPROOT"):
        monkeypatch.delenv(key, raising=False)
    config = SimpleNamespace(getoption=lambda key: key == "runxfail")
    with pytest.raises(ValueError, match="suppress xfail"):
        w52.CheckInputs(ROOT).pytest_collection_finish(SimpleNamespace(config=config))


def test_changed_cache_stops_collection_and_fixture_setup(tmp_path, monkeypatch):
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_DEBUG_TEMPROOT"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    plugin = w52.CheckInputs(tmp_path)
    monkeypatch.setattr(w52, "gettempdir", lambda: str(tmp_path.parent))
    with pytest.raises(ValueError, match="cache differs"):
        plugin.pytest_collection_finish(SimpleNamespace(config=SimpleNamespace(getoption=lambda key: False)))
    with pytest.raises(ValueError, match="cache differs"):
        plugin.pytest_fixture_setup(SimpleNamespace(argname="prepared_slots_w52"))


def complete_summary():
    return {
        **w52.run_identity(), "exit_code": 0, "selected_cases": 46, "cases_with_teardown_report": 46,
        "phase_outcomes": {"setup:passed": 46, "call:passed": 46, "teardown:passed": 46},
    }


@pytest.mark.parametrize("key", [
    "GITHUB_SHA", "TEST_TELEMETRY_PR_HEAD", "GITHUB_RUN_ATTEMPT",
    "GITHUB_JOB", "GITHUB_EVENT_NAME", "GITHUB_WORKFLOW", "GITHUB_RUN_ID",
])
def test_execution_and_summary_both_match_the_original_identity(monkeypatch, key):
    identity = w52.run_identity()
    w52.check_summary(complete_summary(), identity, 46)
    with monkeypatch.context() as changes:
        changes.setenv(key, "changed-in-pytest")
        altered = complete_summary()
        with pytest.raises(ValueError, match="changed during pytest"):
            w52.check_summary(altered, identity, 46)
    with pytest.raises(ValueError, match="telemetry identity"):
        w52.check_summary(altered, identity, 46)


@pytest.mark.parametrize("change", [
    {"selected_cases": 45}, {"cases_with_teardown_report": 45}, {"exit_code": 1},
    {"phase_outcomes": {"setup:passed": 46, "call:passed": 46, "teardown:failed": 46}},
])
def test_summary_must_corroborate_execution(change):
    with pytest.raises(ValueError, match="telemetry"):
        w52.check_summary({**complete_summary(), **change}, w52.run_identity(), 46)


def start_launcher(directory, *args, options=()):
    return subprocess.run(
        [sys.executable, *options, "-P", "-m", "tools.run_w52_inputs", *args],
        cwd=directory, capture_output=True, timeout=30, check=False,
        env={**os.environ, "PYTHONPATH": str(ROOT), "RUNNER_TEMP": str(directory), "TMPDIR": str(directory)},
    )


def test_python_without_assertions_stops_before_preparation(tmp_path):
    result = start_launcher(tmp_path, options=("-O",))
    assert result.returncode != 0 and b"W52 requires Python assertions" in result.stderr
    assert not (tmp_path / "w52-evidence").exists()


def test_arbitrary_cli_destination_is_rejected(tmp_path):
    outside = tmp_path / "other"
    result = start_launcher(tmp_path, str(outside))
    assert result.returncode != 0 and b"takes no path arguments" in result.stderr
    assert not outside.exists() and not (tmp_path / "w52-evidence").exists()


def test_temporary_directory_cannot_silently_fall_back(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(w52, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path.parent))
    monkeypatch.setenv("TMPDIR", str(tmp_path.parent))
    with pytest.raises(ValueError, match="runner temporary directory"):
        w52.output_directory()


@pytest.mark.parametrize("requested", [None, "", "unexpected"])
def test_cached_or_fallback_temp_dir_cannot_mask_bad_configuration(tmp_path, monkeypatch, requested):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(w52, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    if requested is None:
        monkeypatch.delenv("TMPDIR", raising=False)
    else:
        monkeypatch.setenv("TMPDIR", requested)
    with pytest.raises(ValueError, match="explicit runner TMPDIR"):
        w52.output_directory()


def test_matching_declared_root_does_not_authorize_a_stale_cache(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setattr(w52, "gettempdir", lambda: str(tmp_path.parent))
    with pytest.raises(ValueError, match="cache differs"):
        w52.output_directory()


def test_relative_cached_root_cannot_follow_a_later_directory_change(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(w52, "gettempdir", lambda: ".")
    with pytest.raises(ValueError, match="cache differs"):
        w52.require_runner_root(tmp_path, {"TMPDIR": str(tmp_path), "RUNNER_TEMP": str(tmp_path)})


@pytest.mark.parametrize("root", [ROOT, ROOT / "tests", ROOT.parent])
def test_runner_directory_cannot_overlap_the_checkout(root, monkeypatch):
    monkeypatch.setattr(w52, "gettempdir", lambda: str(root))
    with pytest.raises(ValueError, match="the checkout"):
        w52.require_runner_root(root, {"TMPDIR": str(root), "RUNNER_TEMP": str(root)})


def test_public_or_foreign_parent_is_rejected(monkeypatch):
    monkeypatch.setattr(os, "geteuid", lambda: 10, raising=False)
    with pytest.raises(ValueError, match="publicly writable"):
        w52.require_private_parent(SimpleNamespace(st_mode=0o1777, st_uid=10))
    with pytest.raises(ValueError, match="group"):
        w52.require_private_parent(SimpleNamespace(st_mode=0o770, st_uid=10))
    with pytest.raises(ValueError, match="owned by the runner"):
        w52.require_private_parent(SimpleNamespace(st_mode=0o755, st_uid=11))
    w52.require_private_parent(SimpleNamespace(st_mode=0o755, st_uid=10))


def test_cached_root_does_not_authorize_an_unrelated_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path.parent))
    monkeypatch.setenv("TMPDIR", str(tmp_path.parent))
    monkeypatch.setattr(w52, "gettempdir", lambda: str(tmp_path.parent))
    with pytest.raises(ValueError, match="runner temporary directory"):
        w52.output_directory()
    assert not (tmp_path / "w52-evidence").exists()


def test_no_prior_evidence_is_consumed_or_overwritten(tmp_path, monkeypatch):
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_DEBUG_TEMPROOT"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(w52, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    output = tmp_path / "w52-evidence"
    output.mkdir()
    original = output / "events.jsonl"
    original.write_bytes(b"old")
    with pytest.raises(FileExistsError):
        w52.run(w52.output_directory())
    assert original.read_bytes() == b"old"


@pytest.mark.parametrize("extra", ["pr_critical", "long_season"])
def test_smoke_changes_require_explicit_review(extra):
    item = SimpleNamespace(nodeid="a", get_closest_marker=lambda key: key if key in ("smoke", extra) else None)
    with pytest.raises(ValueError, match="changed scope"):
        w52.check_role(item)


def smoke_only(key):
    return key if key == "smoke" else None


def test_collection_rejects_hidden_cases_and_a_changed_fixture_with_the_same_id():
    expected = w52.read_roster()
    items = []
    for node, slots, raw in expected:
        names = ["prepared_slots"] if slots else []
        if raw:
            names.extend(["raw_checkpoint", "_checkpoint_input"])
        items.append(SimpleNamespace(nodeid=node, fixturenames=names, get_closest_marker=smoke_only))
    w52.validate_collection(items, expected)
    with pytest.raises(ValueError, match="case list"):
        w52.validate_collection(items[1:], expected)
    items[-1].get_closest_marker = lambda _: None
    with pytest.raises(ValueError, match="smoke marker"):
        w52.validate_collection(items, expected)
    items[-1].get_closest_marker = smoke_only
    items[0].fixturenames.clear()
    with pytest.raises(ValueError, match="fixture bindings"):
        w52.validate_collection(items, expected)


def fixture(name, owner):
    path, scope = w52.INPUTS[name]
    return {
        "kind": "fixture_setup", "fixture": f"{path}:23::{name}",
        "scope": scope, "owner_node_id": owner,
    }


def events_for(roster):
    yield {"kind": "selection", "node_ids": [row[0] for row in roster]}
    for i, (node, _, raw) in enumerate(roster):
        if i == 0:
            yield fixture("prepared_slots_w52", "")
            yield fixture("prepared_slots", "")
        # The first observed v13 consumer in the original collection.
        if node.endswith("::test_decoded_json_parse_equals_the_original_json_dumps_parse"):
            yield fixture("_checkpoint_input", w52.MODULES[1])
        if i >= 8:
            yield fixture("_clean_memo", node)
        if raw:
            yield fixture("raw_checkpoint", node)
        for phase in ("setup", "call", "teardown"):
            yield {"kind": "phase", "node_id": node, "phase": phase, "outcome": "passed", "xfail": False}


def first_setup(events, name):
    return next(i for i, row in enumerate(events) if row.get("fixture", "").endswith("::" + name))


@pytest.mark.parametrize("name", list(w52.INPUTS))
def test_late_setup_or_absent_cleanup_is_rejected(name):
    rows = w52.read_roster()
    events = list(events_for(rows))
    w52.verify_run(iter(events), rows)
    index = first_setup(events, name)
    setup = events.pop(index)
    with pytest.raises(ValueError):
        w52.verify_run(iter(events), rows)
    events.insert(index + 1, setup)
    with pytest.raises(ValueError):
        w52.verify_run(iter(events), rows)


@pytest.mark.parametrize(("slots", "raw"), [(False, True), (True, 1), (1, False)])
def test_invalid_flags_are_rejected(slots, raw):
    with pytest.raises(ValueError):
        w52.validate_flags(slots, raw)


@pytest.mark.parametrize(("index", "change"), [
    (0, {"node_ids": []}),
    (1, {"fixture": "other.py:23::prepared_slots_w52"}),
    (2, {"scope": "function"}),
    (1, {"owner_node_id": "wrong module"}),
    (2, {"owner_node_id": "another case"}),
    (-3, {"node_id": "another case"}),
    (-2, {"outcome": "skipped"}),
    (-2, {"xfail": True}),
    (-1, {"outcome": "failed"}),
    (-1, {"kind": "unexpected"}),
])
def test_reject_a_changed_execution_even_at_the_same_size(index, change):
    rows = w52.read_roster()
    events = list(events_for(rows))
    w52.verify_run(iter(events), rows)
    events[index].update(change)
    with pytest.raises(ValueError):
        w52.verify_run(iter(events), rows)


@pytest.mark.parametrize("index", [0, 1, 3, 4, -3, -2, -1])
def test_a_missing_or_repeated_selection_setup_or_phase_cannot_be_credited(index):
    rows = w52.read_roster()
    events = list(events_for(rows))
    record = events.pop(index)
    with pytest.raises(ValueError):
        w52.verify_run(iter(events), rows)
    with pytest.raises(ValueError):
        w52.verify_run(iter([*events, record, record]), rows)
