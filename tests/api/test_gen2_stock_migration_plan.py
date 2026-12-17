"""Actual stock native fork + Viewer staging at the Gen II migration boundary."""
from contextlib import closing
import json
import sqlite3
import subprocess

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup
from tests.api.test_gen2_admin_restore import _digest, _parity
from tests.api.test_gen2_internal import TOUR, call, invoke, serve
from tests.api.test_native_fork_public_continuation import fork
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke


def _plan(path):
    report = json.loads(subprocess.run(invoke("plan-migration", path, "--run", "run"),
                                       capture_output=True, text=True, check=True, timeout=120).stdout)
    assert report["schema_version"] == "gen2_stock_migration_plan.v1"
    fingerprint = report.pop("plan_fingerprint")
    assert fingerprint == canonical_hash(report)
    return report


def _branches(report):
    return {entry["branch_id"]: entry for entry in report["branches"]}


def test_stock_viewer_and_native_fork_migration_preflight(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, target, rejected, corrupt = (
        tmp_path / name for name in ("source.sqlite", "target.sqlite", "rejected.sqlite", "corrupt.sqlite")
    )
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo, _ = setup(stock, RunCalendar(52, 1, 2030, 2), 8)
        first = inspect(stock)
        week = first["state"]["week"]
        # Real v2 Edition creation lifts the initialized pre-global authority
        # through production upgrade into v13/v5; no sporting slot is played.
        execute(stock, command(first, "create-edition", name="global-format", data={
            "schema_version": "calendar_tournament_edition.v2",
            "simulation_seed": 891, "edition_id": "global-format", "name": "global-format",
            "week": {**week, "week": 4}, "announcement_week": {**week, "week": 3},
            "start_slot": 1, "main_entrant_count": 4, "ranked": True,
            "validity_weeks": 52, "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
        }))
        save_tour(stock)
        initial = inspect(stock)
        start = initial["saved_head_revision_id"]
        components = repo.get_branch_saved_revision(revision_id=start).payload["content"]
        assert components["calendar_player_sporting_checkpoint"]["state"]["schema_version"] == "calendar_sporting_checkpoint.v13"
        assert components["calendar_tour_authority"]["state"]["schema_version"] == "calendar_tour_authority.v5"
        # Real stock preview/confirmed creation; the native runtime overlay
        # has its own Saved owner, not a Gen II ledger-only pointer.
        created = fork(stock, start, name="Stock alternative")
        fork_id, fork_head = created["branch_id"], created["saved_head_revision_id"]
        draft_url = stock.base_url + "/run-containers/run/branches/branch/working-draft"
        version = call("GET", draft_url, 200)["draft_version"]
        staged = call("PUT", draft_url + "/viewer-branch", 200, {
            "viewer_branch_id": fork_id, "expected_draft_version": version,
        })
        assert repo.get_run_container(run_id="run").viewer_branch_id == "branch"
        before = _dump(source)
        staged_plan = _plan(source)
        assert _dump(source) == before
        entries = _branches(staged_plan)
        assert set(entries) == {"branch", fork_id}
        assert staged_plan["source_current_viewer_branch_id"] == "branch"
        assert entries["branch"]["draft_status"] == "dirty"
        assert entries["branch"]["saved_head_revision_id"] == start
        assert entries["branch"]["blockers"] == ["not_exact_clean_saved_head"]
        assert not entries["branch"]["selected_branch_migration_candidate"]
        assert entries[fork_id]["saved_head_revision_id"] == fork_head
        assert entries[fork_id]["revision_branch_id"] == fork_id
        assert entries[fork_id]["payload_schema_version"] == "native_fork_saved_root.v2"
        assert entries[fork_id]["migration_format"] == "stock_native_fork_overlay"
        assert "stock_native_fork_adapter_required" in entries[fork_id]["blockers"]
        assert not entries[fork_id]["selected_branch_migration_candidate"]
        assert not staged_plan["global_viewer_migration_supported"]

        # Explicit stock Save — only now may the current selection change.
        saved = call("POST", draft_url + "/save", 201, {
            "expected_draft_version": staged["draft_version"],
        })
        parent_head = saved["saved_revision"]["revision_id"]
        parent_view = inspect(stock)
        assert parent_view["saved"] and parent_view["saved_head_revision_id"] == parent_head
        assert repo.get_run_container(run_id="run").viewer_branch_id == fork_id
        parent_hash = repo.get_branch_saved_revision(revision_id=parent_head).content_hash
        fork_hash = repo.get_branch_saved_revision(revision_id=fork_head).content_hash

    original = _digest(source)
    plan = _plan(source)
    assert _plan(source) == plan
    entries = _branches(plan)
    assert plan["source_current_viewer_branch_id"] == fork_id
    assert entries["branch"]["historical_saved_viewer_branch_id"] == fork_id
    assert entries["branch"]["source_content_hash"] == parent_hash
    assert entries["branch"]["saved_head_revision_id"] == parent_head
    assert entries["branch"]["selected_branch_migration_candidate"]
    assert entries["branch"]["migration_format"] == "direct_native_v13"
    assert entries["branch"]["blockers"] == []
    assert entries[fork_id]["source_content_hash"] == fork_hash
    assert not entries[fork_id]["selected_branch_migration_candidate"]
    assert entries[fork_id]["is_current_viewer_branch"] and not entries["branch"]["is_current_viewer_branch"]
    assert not plan["full_run_migration_supported"]
    assert "multiple_stock_branch_migration_not_implemented" in plan["full_run_blockers"]
    assert "one_or_more_branch_inputs_unsupported" in plan["full_run_blockers"]
    assert _digest(source) == original

    # Early failure from real unsupported stock native-fork HEAD; no L2 import
    # or partial destination. The source branch remains eligible independently.
    denied = subprocess.run(invoke("migrate", source, rejected, "--run", "run",
                        "--branch", fork_id, "--saved-head", fork_head),
                        capture_output=True, text=True, timeout=120)
    assert denied.returncode and "Stock native fork overlay requires a Gen II migration adapter" in denied.stderr
    assert not rejected.exists() and _digest(source) == original

    # Preserve the existing explicitly selected one-branch conversion. Do
    # not treat the current stock Viewer pointer as migrated or selectable.
    evidence = json.loads(subprocess.run(invoke("migrate", source, target, "--run", "run",
                            "--branch", "branch", "--saved-head", parent_head),
                            capture_output=True, text=True, check=True, timeout=120).stdout)
    assert evidence["revision_id"] == parent_head
    with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("SELECT branch_id,head_revision_id FROM l5_branches").fetchall() == [
            ("branch", parent_head)
        ]
    with serve(target, "--run", "run", "--branch", "branch") as (base, health):
        assert health["engine"] == "gen2"
        view = call("GET", base + TOUR, 200)
        _parity(view, parent_view)
        assert view["saved_head_revision_id"] == parent_head
        call("GET", base + TOUR.replace("/branches/branch/", "/branches/" + fork_id + "/"), 404)
    assert _digest(source) == original

    # Deliberately corrupt a disposable copy's Run-level selector, not actual
    # source data. No guessed Viewer owner or plan on a foreign pointer.
    copy_database(source, corrupt)
    with closing(sqlite3.connect(corrupt)) as db:
        db.execute("UPDATE runs SET official_branch_id='missing-viewer' WHERE run_id='run'")
        db.commit()
    corrupted = _digest(corrupt)
    failed = subprocess.run(invoke("plan-migration", corrupt, "--run", "run"),
                            capture_output=True, text=True, timeout=120)
    assert failed.returncode and "no valid saved Viewer Branch" in failed.stderr
    assert _digest(corrupt) == corrupted and _digest(source) == original
    print("GEN2_STOCK_MIGRATION_PLAN_PASS", len(entries), 1, 1, flush=True)
