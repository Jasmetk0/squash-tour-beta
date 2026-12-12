"""Authority tests for W30 collection; these fixtures never simulate the product."""
from __future__ import annotations

import json

import pytest

from tools import run_internal_acceptance, run_w30_acceptance
from tools.release_evidence import artifact, json_digest, write_json
from tools.run_internal_acceptance import BOOTSTRAP_IDS
from tools.run_manual_pair_diagnostic import BROWSER_ID
from tools.run_w30_acceptance import EXIT_SCOPE, W30_ID, W30Acceptance

pytestmark = pytest.mark.pr_critical
SHA = "a" * 40


@pytest.fixture
def acceptance(tmp_path, monkeypatch):
    monkeypatch.setattr(
        run_internal_acceptance, "source_identity",
        lambda sha: {"tested_sha": sha, "tracked_and_untracked_source_clean": True},
    )
    return W30Acceptance(sha=SHA, output=tmp_path, note="Synthetic unit fixture")


def complete(run):
    for identity in BOOTSTRAP_IDS:
        run.rows[identity].update(status="passed", tested_sha=SHA)
    run.rows[BROWSER_ID].update(
        status="blocked", tested_sha=SHA, observation_validated=True,
        probe_status="completed",
    )
    run.rows[W30_ID].update(status="passed", tested_sha=SHA, evidence_validated=True)


def report(run):
    return json.loads((run.output / "matrix.json").read_text(encoding="utf-8"))


def test_completed_w30_collection_keeps_whole_acceptance_blocked(acceptance, capsys):
    complete(acceptance)
    assert acceptance.finish() == 0
    saved = report(acceptance)
    assert saved["diagnostic_status"] == "completed"
    assert saved["layer_status"] == "blocked"
    assert saved["exit_code_scope"] == EXIT_SCOPE
    assert saved["selected_ids"] == [*BOOTSTRAP_IDS, BROWSER_ID, W30_ID]
    assert saved["gate"]["release_approved"] is False
    assert saved["gate"]["owner_decision_required"] is True
    assert saved["gate"]["evidence_status"] == "incomplete"
    assert len(saved["gate"]["outstanding_required_checks"]) == 21
    assert W30_ID not in saved["gate"]["outstanding_required_checks"]
    console = json.loads(capsys.readouterr().out)
    assert console["status_counts"] == {
        "passed": 10, "pending": 16, "blocked": 5, "failed": 0, "running": 0,
    }


@pytest.mark.parametrize("status", ("pending", "blocked", "failed", "running"))
def test_parent_success_cannot_hide_unfinished_w30(acceptance, status):
    complete(acceptance)
    acceptance.rows[W30_ID]["status"] = status
    assert acceptance.finish() == 1
    assert report(acceptance)["diagnostic_status"] == "failed"
    assert report(acceptance)["gate"]["release_approved"] is False


@pytest.mark.parametrize("change", (
    {"evidence_validated": False}, {"evidence_validated": None},
    {"tested_sha": "b" * 40}, {"tested_sha": None},
))
def test_w30_status_alone_is_not_validated_evidence(acceptance, change):
    complete(acceptance)
    acceptance.rows[W30_ID].update(change)
    assert acceptance.finish() == 1


@pytest.mark.parametrize("identity", BOOTSTRAP_IDS)
def test_w30_pass_cannot_hide_a_failed_original_check(acceptance, identity):
    complete(acceptance)
    acceptance.rows[identity]["status"] = "failed"
    assert acceptance.finish() == 1


def test_w30_pass_cannot_hide_an_unvalidated_browser_blocker(acceptance):
    complete(acceptance)
    acceptance.rows[BROWSER_ID]["observation_validated"] = False
    assert acceptance.finish() == 1


def test_source_change_invalidates_w30_as_well_as_bootstrap(acceptance, monkeypatch):
    complete(acceptance)

    def source_changed(_sha):
        raise ValueError("Tracked or untracked source changed")

    monkeypatch.setattr(run_internal_acceptance, "source_identity", source_changed)
    assert acceptance.finish() == 1
    assert acceptance.rows[W30_ID]["status"] == "failed"
    assert all(acceptance.rows[key]["status"] == "failed" for key in BOOTSTRAP_IDS)
    assert report(acceptance)["gate"]["evidence_status"] == "invalid_source"


def test_rejected_child_report_never_marks_w30_passed(acceptance, monkeypatch):
    monkeypatch.setattr(acceptance, "command", lambda *_args: True)

    def reject(_path, _sha):
        raise ValueError("Raw W30 evidence did not match")

    monkeypatch.setattr(run_w30_acceptance, "validate_w30_report", reject)
    with pytest.raises(ValueError, match="Raw W30 evidence"):
        acceptance.w30_probe()
    assert acceptance.rows[W30_ID]["status"] != "passed"
    assert acceptance.finish() == 1


def test_failed_child_is_not_validated(acceptance, monkeypatch):
    monkeypatch.setattr(acceptance, "command", lambda *_args: False)

    def unexpected_validation(*_args):
        raise AssertionError("A failed command must not be validated")

    monkeypatch.setattr(run_w30_acceptance, "validate_w30_report", unexpected_validation)
    assert acceptance.w30_probe() is False
    assert acceptance.rows[W30_ID]["status"] != "passed"


def test_failed_w30_skips_the_costly_composition(acceptance, monkeypatch):
    monkeypatch.setattr(acceptance, "w30_probe", lambda: False)

    def unexpected_bootstrap(_run):
        raise AssertionError("Failed W30 must stop before expensive composition")

    monkeypatch.setattr(run_w30_acceptance, "exercise_bootstrap", unexpected_bootstrap)
    run_w30_acceptance.exercise(acceptance)


def test_successful_w30_continues_with_the_existing_composition(acceptance, monkeypatch):
    monkeypatch.setattr(acceptance, "w30_probe", lambda: True)
    calls = []
    monkeypatch.setattr(run_w30_acceptance, "exercise_bootstrap", calls.append)
    run_w30_acceptance.exercise(acceptance)
    assert calls == [acceptance]


def test_validated_result_is_bound_to_matrix_command_and_input(acceptance, monkeypatch):
    target = acceptance.output / "w30"
    target.mkdir()
    write_json(target / "input.json", {"fixture": "synthetic-validator-unit-only"})
    write_json(target / "raw.json", {"fixture": "synthetic-raw-unit-only"})
    result = {
        "status": "passed",
        "configuration": {"weeks_per_season": 30, "population": 4},
        "identities": {"run_id": "unit-run", "branch_id": "unit-branch"},
        "input": artifact(target, target / "input.json"),
        "artifacts": {"raw": artifact(target, target / "raw.json")},
        "checks": {"all_weeks": {"status": "passed", "elapsed_seconds": 1.25}},
    }
    write_json(target / "result.json", result)

    def command(ids, argv, label, timeout):
        assert ids == (W30_ID,)
        assert argv[-4:] == ["--expected-sha", SHA, "--output", str(target)]
        assert label == W30_ID
        assert timeout == 2400
        acceptance.rows[W30_ID]["command_ids"].append("01-w30")
        return True

    monkeypatch.setattr(acceptance, "command", command)
    monkeypatch.setattr(run_w30_acceptance, "validate_w30_report", lambda *_args: result)
    assert acceptance.w30_probe() is True
    row = acceptance.rows[W30_ID]
    assert row["status"] == "passed"
    assert row["evidence_validated"] is True
    assert row["tested_sha"] == SHA
    assert row["command_ids"] == ["01-w30"]
    assert row["configuration_sha256"] == json_digest(result["configuration"])
    assert row["input"]["sha256"] == result["input"]["sha256"]
    assert row["input"]["run_id"] == "unit-run"
    assert row["input"]["materialized"] is True
    assert row["stage_elapsed_seconds"] == {"all_weeks": 1.25}
    assert {item["path"] for item in row["evidence"]} == {
        "w30/result.json", "w30/input.json", "w30/raw.json",
    }
    assert row["input"]["source_mode"] == "synthetic_w30_production_http_sqlite"
