"""Orchestration guards; synthetic records are never product acceptance."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

from tools import combine_calendar_acceptance as combine
from tools import run_calendar_acceptance as runner
from tools.release_calendar_baseline import BASELINE_IDS, PASS_IDS
from tools.release_calendar_plan import COMPONENTS, ROW_COMPONENTS, build_argv
from tools.release_evidence import json_digest
from tools.run_internal_acceptance import Acceptance

# Keep these evidence contracts in the existing focused PR-critical selection.
pytestmark = pytest.mark.pr_critical


SHA = "a" * 40


def test_plan_preserves_exact_worker_browser_and_extension_obligations():
    api = [node for part in COMPONENTS.values()
           if part["row_id"] in {"w80", "calendar_extension"} for node in part["selectors"]]
    assert len(api) == len(set(api)) == 13
    assert len(ROW_COMPONENTS["w80"]) == 2
    assert sum(len(COMPONENTS[key]["selectors"])
               for key in ROW_COMPONENTS["calendar_extension"]) == 12
    browser = build_argv("w80-browser", "python", Path("/evidence"))
    assert browser[:4] == ["timeout", "--signal=TERM", "--kill-after=10s", "18m"]
    assert browser[-6:] == ["--width", "80", "--offset", "80", "--players", "1000"]
    assert not any(flag in browser for flag in ("--prepared", "--prepare-only", "-O"))
    assert COMPONENTS["w80-worker"]["restart_kind"] == "worker"
    assert COMPONENTS["extension-final-w80"]["restart_kind"] == "extension"
    for part in COMPONENTS.values():
        for path in part["source_paths"]:
            assert (runner.ROOT / path).is_file(), path


@pytest.mark.parametrize("states,expected", [
    ({"worker": "passed", "browser": "passed"}, "passed"),
    ({"worker": "passed", "browser": "failed"}, "failed"),
    ({"worker": "failed", "browser": "missing"}, "failed"),
    ({"worker": "passed"}, "pending"),
    ({}, "pending"),
])
def test_row_requires_each_component_without_hiding_failure(states, expected):
    results = {key: {"status": status} for key, status in states.items()}
    assert combine.row_status(("worker", "browser"), results) == expected
    assert combine.row_status((), results) == "pending"


def make_composition(tmp_path, monkeypatch):
    monkeypatch.setattr("tools.run_internal_acceptance.source_identity",
                        lambda sha: {"tested_sha": sha, "tracked_and_untracked_source_clean": True})
    output = tmp_path / "combined"
    output.mkdir()
    return combine.CalendarComposition(
        sha=SHA, output=output, inputs=tmp_path / "inputs", note="Synthetic orchestration test")


def completed_components(run):
    run.report["diagnostics"] = {
        "calendar_import_gap": {"diagnostic_status": "completed", "acceptance_status": "blocked"},
    }
    for identity in PASS_IDS:
        run.rows[identity].update(status="passed", tested_sha=SHA)
    run.rows["manual_pair_browser"].update(status="blocked", tested_sha=SHA)
    run.report["component_results"] = {
        "baseline": {"status": "passed"},
        **{key: {"status": "passed", "configuration": part["configuration"],
                 "input": {"materialized": True}, "evidence": [], "command_ids": []}
           for key, part in COMPONENTS.items()},
    }


def test_completed_collection_keeps_browser_blocker_and_release_unapproved(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.calendar_rows()
    assert run.finish() == 0
    result = json.loads((run.output / "result.json").read_text())
    assert result["status_counts"] == {
        "passed": 13, "pending": 13, "blocked": 5, "failed": 0, "running": 0}
    assert result["layer_status"] == "blocked"
    assert result["gate"]["evidence_status"] == "incomplete"
    assert result["release_approved"] is False
    assert result["gate"]["release_approved"] is False
    assert run.rows["calendar_semantics"]["status"] == "blocked"


def test_failed_browser_preserves_independent_extension_pass(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.report["component_results"]["w80-browser"] = {"status": "failed", "reason": "actual timeout"}
    run.calendar_rows()
    assert run.rows["w80"]["status"] == "failed"
    assert run.rows["calendar_extension"]["status"] == "passed"
    assert run.finish() == 1
    assert run.report["gate"]["evidence_status"] == "incomplete"
    assert run.report["gate"]["release_approved"] is False


def test_missing_extension_case_cannot_be_promoted_by_other_passes(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.report["component_results"]["extension-final-w80"] = {"status": "missing"}
    run.calendar_rows()
    assert run.rows["w80"]["status"] == "passed"
    assert run.rows["calendar_extension"]["status"] == "pending"
    assert run.finish() == 1


def test_missing_baseline_does_not_invent_product_failures(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    run.baseline()
    assert run.report["component_results"]["baseline"]["status"] == "missing"
    assert all(run.rows[key]["status"] == "pending" for key in BASELINE_IDS)
    assert run.finish() == 1


def test_rejected_component_retains_input_command_and_failure_provenance(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    directory = run.inputs / ("calendar-w80-browser-" + SHA)
    directory.mkdir(parents=True)
    report = {
        "schema_version": "prealpha_calendar_component.v1",
        "tested_sha": SHA, "component_id": "w80-browser", "status": "failed",
        "error": "18-minute timeout",
        "commands": [{"id": "main", "argv": ["timeout", "18m"], "returncode": 124}],
    }
    (directory / "result.json").write_text(json.dumps(report))
    (directory / "input.json").write_text('{"fixture":"retained failure input"}')
    (directory / "main.log").write_text("Recorded product failure")
    monkeypatch.setattr(combine, "validate_component",
                        lambda *_: (_ for _ in ()).throw(ValueError("Component did not pass")))
    run.component("w80-browser")
    result = run.report["component_results"]["w80-browser"]
    assert result["status"] == "failed"
    assert result["reported_status"] == "failed"
    assert result["reported_error"] == "18-minute timeout"
    assert result["reported_commands"][0]["returncode"] == 124
    paths = {ref["path"] for ref in result["evidence"]}
    assert "bundles/w80-browser/result.json" in paths
    assert "bundles/w80-browser/input.json" in paths
    assert "bundles/w80-browser/main.log" in paths


def test_linked_download_cannot_supply_composed_evidence(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    source = run.inputs / ("calendar-w80-browser-" + SHA)
    source.mkdir(parents=True)
    secret = tmp_path / "outside.txt"
    secret.write_text("outside")
    try:
        (source / "linked.txt").symlink_to(secret)
    except OSError:
        pytest.skip("Symlink creation unavailable on this test host")
    with pytest.raises(ValueError, match="Linked"):
        run.bundle("w80-browser")


def test_rebase_preserves_original_command_and_configuration():
    value = {"id": "main", "argv": ["python", "real-tool"], "log": {
        "path": "main.log", "sha256": "1" * 64, "bytes": 12}}
    original = deepcopy(value)
    copied = combine.copied_command(value, "component", "bundles/component")
    assert copied["id"] == "component:main"
    assert copied["log"]["path"] == "bundles/component/main.log"
    assert copied["argv"] == original["argv"]
    assert value == original


def test_input_copy_records_exact_source_bytes(tmp_path, monkeypatch):
    root, output = tmp_path / "source", tmp_path / "evidence"
    root.mkdir()
    output.mkdir()
    (root / "fixture.py").write_bytes(b"fixture = 'exact UTF-8 bytes'\n")
    monkeypatch.setattr(runner, "ROOT", root)
    plan = {"source_paths": ("fixture.py",), "configuration": {"width": 80},
            "selectors": ("exact::test",)}
    monkeypatch.setitem(runner.COMPONENTS, "synthetic-copy", plan)
    ref = runner.source_input("synthetic-copy", SHA, output)
    data = json.loads((output / ref["path"]).read_text())
    assert data["tested_sha"] == SHA and data["selectors"] == ["exact::test"]
    copy = output / data["source_files"][0]["artifact"]["path"]
    assert copy.read_bytes() == (root / "fixture.py").read_bytes()
    assert data["configuration"] == plan["configuration"]


def test_browser_requires_explicit_installed_chromium(tmp_path, monkeypatch):
    monkeypatch.delenv("CHROME_BIN", raising=False)
    with pytest.raises(ValueError, match="CHROME_BIN"):
        runner.command_environment(True)
    monkeypatch.setenv("CHROME_BIN", str(tmp_path / "missing-chromium"))
    with pytest.raises(ValueError, match="CHROME_BIN"):
        runner.command_environment(True)


def test_pytest_filter_cannot_deselect_the_explicit_contract():
    overrides = runner.command_environment(False)
    assert overrides["GITHUB_EVENT_NAME"] == "internal_calendar_acceptance"
    assert overrides["PYTHONOPTIMIZE"] == "0"


def test_failed_main_stops_before_reopen_and_never_grants_pass(tmp_path, monkeypatch):
    output = tmp_path / "component"
    output.mkdir()
    monkeypatch.setattr(runner, "source_identity",
                        lambda sha: {"tested_sha": sha, "tracked_and_untracked_source_clean": True})
    run = runner.CalendarComponent(component_id="w80-worker", sha=SHA, output=output, note="unit")
    monkeypatch.setattr(runner, "source_input", lambda *_: {"path": "input.json"})
    calls = []
    def fail(label, *_):
        calls.append(label)
        return False
    monkeypatch.setattr(run, "command", fail)
    assert run.run() == 1
    assert calls == ["main"]
    assert run.report["status"] == "failed" and run.report["release_approved"] is False
    assert "existing acceptance command failed" in run.report["error"]


def test_composition_source_change_revokes_passes(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.calendar_rows()
    monkeypatch.setattr("tools.run_internal_acceptance.source_identity",
                        lambda _: (_ for _ in ()).throw(ValueError("dirty")))
    assert run.finish() == 1
    assert run.report["gate"]["evidence_status"] == "invalid_source"
    assert all(run.rows[key]["status"] == "failed" for key in PASS_IDS)


def test_collected_product_violation_fails_semantics_but_not_evidence_collection(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.report["diagnostics"]["calendar_import_gap"]["acceptance_status"] = "failed"
    run.calendar_rows()
    row = run.rows["calendar_semantics"]
    assert row["component_status"] == "passed"
    assert row["evidence_validated"] is True
    assert row["scope_complete"] is False
    assert row["status"] == "failed"
    assert run.finish() == 0
    assert run.report["diagnostic_status"] == "completed"
    assert run.report["layer_status"] == "failed"
    assert run.report["gate"]["release_approved"] is False


def test_missing_import_diagnostic_prevents_completed_collection(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.report["diagnostics"].clear()
    run.calendar_rows()
    assert run.rows["calendar_semantics"]["status"] == "blocked"
    assert run.finish() == 1
    assert run.report["gate"]["release_approved"] is False
