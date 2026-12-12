"""Unit contracts for diagnostic exit codes; these do not execute the product."""
from __future__ import annotations

import json

import pytest

from tools import run_internal_acceptance
from tools.run_internal_acceptance import BOOTSTRAP_IDS
from tools.run_manual_pair_diagnostic import BROWSER_ID, ManualPairDiagnostic

pytestmark = pytest.mark.pr_critical
SHA = "a" * 40


@pytest.fixture
def diagnostic(tmp_path, monkeypatch):
    monkeypatch.setattr(
        run_internal_acceptance, "source_identity",
        lambda sha: {"tested_sha": sha, "tracked_and_untracked_source_clean": True},
    )
    return ManualPairDiagnostic(sha=SHA, output=tmp_path, note="Unit fixture")


def completed_observation(run):
    for identity in BOOTSTRAP_IDS:
        run.rows[identity].update(status="passed", tested_sha=SHA)
    run.rows[BROWSER_ID].update(
        status="blocked", tested_sha=SHA, observation_validated=True,
        probe_status="completed",
    )


def stored_report(run):
    return json.loads((run.output / "matrix.json").read_text(encoding="utf-8"))


def test_catalog_blocker_without_an_observation_is_not_completed(diagnostic):
    for identity in BOOTSTRAP_IDS:
        diagnostic.rows[identity]["status"] = "passed"
    assert diagnostic.finish() == 1
    report = stored_report(diagnostic)
    assert report["diagnostic_status"] == "failed"
    assert report["layer_status"] == "failed"
    assert report["gate"]["release_approved"] is False


def test_completed_diagnostic_leaves_acceptance_blocked(diagnostic):
    completed_observation(diagnostic)
    assert diagnostic.finish() == 0
    report = stored_report(diagnostic)
    assert report["diagnostic_status"] == "completed"
    assert report["layer_status"] == "blocked"
    assert report["exit_code_scope"] == "diagnostic_collection_not_acceptance"
    assert report["gate"]["evidence_status"] == "incomplete"
    assert report["gate"]["release_approved"] is False
    assert report["gate"]["owner_decision_required"] is True
    assert len(report["checks"]) == 31
    assert len(report["gate"]["outstanding_required_checks"]) == 22
    assert BROWSER_ID in report["gate"]["outstanding_required_checks"]
    assert report["selected_ids"] == [*BOOTSTRAP_IDS, BROWSER_ID]
    assert all(
        row["tested_sha"] is None
        for row in report["checks"] if row["id"] not in report["selected_ids"]
    )


@pytest.mark.parametrize("identity", BOOTSTRAP_IDS)
def test_diagnostic_cannot_hide_a_failed_bootstrap(diagnostic, identity):
    completed_observation(diagnostic)
    diagnostic.rows[identity]["status"] = "failed"
    assert diagnostic.finish() == 1
    assert stored_report(diagnostic)["diagnostic_status"] == "failed"
    assert diagnostic.rows[identity]["status"] != "passed"


@pytest.mark.parametrize("status", ("pending", "blocked", "running"))
def test_incomplete_bootstrap_is_not_a_completed_diagnostic(diagnostic, status):
    completed_observation(diagnostic)
    diagnostic.rows["build_windows"]["status"] = status
    assert diagnostic.finish() == 1
    assert stored_report(diagnostic)["diagnostic_status"] == "failed"


@pytest.mark.parametrize("status", ("passed", "pending", "failed", "running"))
def test_reproduction_does_not_certify_an_unimplemented_pass_path(diagnostic, status):
    completed_observation(diagnostic)
    diagnostic.rows[BROWSER_ID]["status"] = status
    assert diagnostic.finish() == 1
    assert stored_report(diagnostic)["layer_status"] == "failed"


@pytest.mark.parametrize("probe_status", ("failed", "running", None))
def test_probe_completion_is_required(diagnostic, probe_status):
    completed_observation(diagnostic)
    diagnostic.rows[BROWSER_ID]["probe_status"] = probe_status
    assert diagnostic.finish() == 1


def test_a_recorded_execution_failure_prevents_completion(diagnostic):
    completed_observation(diagnostic)
    diagnostic.report["failure"] = "Captured child timeout"
    assert diagnostic.finish() == 1


def test_source_change_invalidates_passes_and_observed_blocker(diagnostic, monkeypatch):
    completed_observation(diagnostic)

    def changed_source(_sha):
        raise ValueError("Source became dirty")

    monkeypatch.setattr(run_internal_acceptance, "source_identity", changed_source)
    assert diagnostic.finish() == 1
    report = stored_report(diagnostic)
    assert report["source_valid"] is False
    assert report["gate"]["evidence_status"] == "invalid_source"
    assert all(diagnostic.rows[identity]["status"] == "failed" for identity in BOOTSTRAP_IDS)
    assert diagnostic.rows[BROWSER_ID]["status"] == "failed"
    assert diagnostic.rows[BROWSER_ID]["observed_status"] == "blocked"
    assert report["gate"]["release_approved"] is False


def test_unfinished_browser_command_remains_a_failed_attempt(diagnostic):
    completed_observation(diagnostic)
    diagnostic.rows[BROWSER_ID].update(status="running", observation_validated=False)
    assert diagnostic.finish() == 1
    assert diagnostic.rows[BROWSER_ID]["status"] == "failed"
    assert diagnostic.rows[BROWSER_ID]["reason"] == "No validated completion evidence"


def test_console_exposes_the_acceptance_and_diagnostic_scopes(diagnostic, capsys):
    completed_observation(diagnostic)
    assert diagnostic.finish() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["diagnostic_status"] == "completed"
    assert result["layer_status"] == "blocked"
    assert result["status_counts"] == {
        "passed": 9, "pending": 17, "blocked": 5, "failed": 0, "running": 0,
    }
    assert len(result["matrix_sha256"]) == 64
