"""Synthetic guards for archive evidence. Only the dedicated jobs run the real flows."""
from __future__ import annotations

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import pytest

from tests.tools.calendar_evidence_fixture import (
    SHA, emit, junit_bytes, mutate_browser, save_report, sqlite_fixture,
)
from tests.tools.test_calendar_acceptance import completed_components, make_composition
from tests.tools.test_release_calendar_semantics import semantic_fixture
from tools import run_calendar_acceptance as runner
from tools.release_calendar_archive_checks import (
    COMPACT_FILES, COMPACT_IMAGES, RESTORE_FILES, RESTORE_IMAGES,
    inventory, played_head,
)
from tools.release_calendar_checkpoint import check_checkpoint_graph, check_checkpoint_rows
from tools.release_calendar_checks import PNG_SIGNATURE, check_fields
from tools.release_calendar_evidence import validate_component
from tools.release_calendar_exports import BROWSERS, EXPORT_ROWS, browser_root
from tools.release_calendar_plan import COMPONENTS, ROW_COMPONENTS, build_argv
from tools.release_calendar_restored_state import check_heads, check_revisions, restore_receipt
from tools.release_evidence import ROOT, artifact
from tools.run_internal_acceptance import load_catalog

pytestmark = pytest.mark.pr_critical

API_IDS = ("export-full-api", "export-custom-api", "export-compact-api")
CHECKPOINT = "export-checkpoint-api"
GAPS = ("export_full", "export_custom", "independent_recovery")


def test_export_workflow_schedules_each_pinned_component_once():
    workflow = (ROOT / ".github/workflows/calendar-internal-acceptance.yml").read_text()
    assert set(BROWSERS) == {"export-full-browser", "export-custom-browser", "export-compact-browser"}
    assert {key for key in COMPONENTS if key.startswith("export-")} == {*API_IDS, CHECKPOINT, *BROWSERS}
    for key in (*API_IDS, CHECKPOINT, *BROWSERS):
        assert workflow.splitlines().count("          - " + key) == 1


@pytest.mark.parametrize("key,components", tuple(EXPORT_ROWS.items()))
def test_export_catalog_uses_the_execution_plan(key, components):
    rows = {r["id"]: r for r in load_catalog()["scenarios"]}
    assert ROW_COMPONENTS[key] == components
    assert rows[key]["default_status"] == "pending"
    assert [cmd[6] for cmd in rows[key]["argv_templates"]] == list(components)


def test_seven_distinct_api_cases_and_no_double_counting():
    assert EXPORT_ROWS["independent_recovery"] == EXPORT_ROWS["export_full"]
    assert EXPORT_ROWS["export_full"] == ("export-full-api", "export-full-browser", CHECKPOINT)
    assert len(COMPONENTS[CHECKPOINT]["selectors"]) == 1
    assert EXPORT_ROWS["export_compact"] == ("export-compact-api", "export-compact-browser")
    nodes = [node for key in API_IDS for node in COMPONENTS[key]["selectors"]]
    assert len(set(nodes)) == len(nodes) == 7
    assert [len(COMPONENTS[key]["selectors"]) for key in API_IDS] == [2, 2, 3]


@pytest.mark.parametrize("identity", API_IDS)
def test_archive_collection_junit_and_physical_databases_are_all_required(tmp_path, identity):
    root, report = semantic_fixture(tmp_path, identity)
    observed = validate_component(root / "result.json", SHA)["verified_observations"]
    assert observed["collection"]["collected_nodes"] == observed["junit"]["executed_nodes"]
    assert observed["retained_sqlite_counts"] == COMPONENTS[identity]["configuration"]["retained_sqlite_counts"]
    next((root / "pytest").rglob("*.db")).unlink()
    save_report(root, report)
    with pytest.raises(ValueError, match="SQLite fixture inventory"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("identity", API_IDS)
@pytest.mark.parametrize("role", ["collection", "execution"])
def test_export_rejects_rehashed_report_with_missing_negative_case(tmp_path, identity, role):
    root, report = semantic_fixture(tmp_path, identity)
    subset = COMPONENTS[identity]["selectors"][:1]
    if role == "execution":
        emit(root / "junit.xml", junit_bytes(subset))
    else:
        emit(root / "collect.log", (subset[0] + "\n").encode())
    save_report(root, report)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("mode,minutes", [("full", 10), ("custom", 5), ("compact", 9)])
def test_browser_invocation_keeps_mode_deadline_and_fresh_direct_work_child(tmp_path, mode, minutes):
    identity = f"export-{mode}-browser"
    argv = build_argv(identity, "python", tmp_path)
    assert argv[:5] == ["timeout", "--signal=TERM", "--kill-after=10s", f"{minutes}m", "python"]
    expected = ("compact_snapshot_export_browser" if mode == "compact"
                else "saved_branch_archive_import_browser")
    assert argv[5] == f"web/acceptance/{expected}.py"
    assert argv[6:-2] == (["--custom"] if mode == "custom" else [])
    assert argv[-2] == "--root" and Path(argv[-1]).parent == Path("work")
    assert argv[-1] != browser_root(identity, tmp_path / "another")


def test_rehashed_w80_success_cannot_satisfy_export(tmp_path):
    from tests.tools.calendar_evidence_fixture import component_fixture

    root, report = component_fixture(tmp_path, "export-full-browser")
    mutate_browser(root, report, lambda data: data.update(restore_performed=True))
    with pytest.raises(ValueError, match="archive browser artifacts"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("identity", tuple(BROWSERS))
def test_preserve_partial_browser_output_and_refuse_reuse(tmp_path, monkeypatch, identity):
    monkeypatch.setattr(runner, "ROOT", tmp_path / "checkout")
    run = object.__new__(runner.CalendarComponent)
    run.component_id = identity
    run.plan = COMPONENTS[identity]
    run.output = tmp_path / "output"

    def failure(label, argv, bound):
        assert label == "main" and bound == run.plan["timeout_seconds"]
        stage = runner.ROOT / argv[-1]
        emit(stage / "backend.log", b"failed at real command boundary")
        return False

    run.command = failure
    assert not run.execute_main()
    assert (run.output / "browser/backend.log").read_bytes() == b"failed at real command boundary"
    with pytest.raises(ValueError, match="fresh"):
        run.execute_main()


@pytest.mark.parametrize("compact", [False, True])
def test_browser_inventory_denies_cross_scope_or_unlisted_leftover_database(tmp_path, compact):
    directory = tmp_path / "browser"
    directory.mkdir()
    target, other = ("source.sqlite", "target.sqlite") if compact else ("target.sqlite", "source.sqlite")
    sqlite_fixture(directory / target)
    for name in (COMPACT_FILES if compact else RESTORE_FILES):
        emit(directory / name, b"synthetic inventory only")
    for name in (COMPACT_IMAGES if compact else RESTORE_IMAGES):
        emit(directory / name, PNG_SIGNATURE + b"synthetic")
    for name in ("evidence.json", "backend.log", "frontend.log"):
        emit(directory / name, {})
    files = {"browser/" + p.name: artifact(tmp_path, p) for p in directory.iterdir()}
    assert inventory(tmp_path, files, compact) == files["browser/" + target]
    sqlite_fixture(directory / other)
    with pytest.raises(ValueError, match="archive browser artifacts"):
        inventory(tmp_path, files, compact)
    files["browser/" + other] = artifact(tmp_path, directory / other)
    with pytest.raises(ValueError, match="archive browser artifacts"):
        inventory(tmp_path, files, compact)


@pytest.mark.parametrize("bad", [False, 1, None, "true", [], {}])
def test_flags_require_an_actual_boolean(bad):
    with pytest.raises(ValueError, match="restore_performed"):
        check_fields({"restore_performed": bad}, {"restore_performed": True})


@pytest.mark.parametrize("missing", ["initial_world", "simulation_slot_match_state", "player_sporting_state"])
def test_empty_source_cannot_claim_a_played_run(missing):
    content = dict.fromkeys(["initial_world", "simulation_slot_match_state", "player_sporting_state"], {})
    revision = SimpleNamespace(revision_id="head")
    archive = SimpleNamespace(envelope=SimpleNamespace(selected_head_revision_id="head"),
                              revisions=[revision])
    revision.payload_json = json.dumps({"content": content})
    played_head(archive)
    del content[missing]
    revision.payload_json = json.dumps({"content": content})
    with pytest.raises(ValueError, match="played-match components"):
        played_head(archive)


def test_retained_run_cannot_substitute_heads_viewer_or_saved_bytes():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE runs(run_id, official_branch_id);
            CREATE TABLE run_branches(run_id, branch_id, saved_head_revision_id);
            CREATE TABLE branch_saved_revisions(run_id, revision_id, branch_id, sequence,
                parent_revision_id, kind, payload_schema_version, content_hash_algorithm,
                content_hash, change_summary_json, created_at, payload_json);
            INSERT INTO runs VALUES ('run','one');
            INSERT INTO run_branches VALUES ('run','one','rev');
            INSERT INTO branch_saved_revisions VALUES
                ('run','rev','one',1,NULL,'initial','v1','sha256','digest','{}','then','body');
        """)
        revision = SimpleNamespace(
            revision_id="rev", branch_id="one", sequence=1, parent_revision_id=None,
            kind="initial", payload_schema_version="v1", content_hash_algorithm="sha256",
            content_hash="digest", change_summary_json="{}", created_at="then", payload_json="body",
        )
        check_heads(db, "run", "one", {"one": "rev"})
        check_revisions(db, "run", [revision])
        with pytest.raises(ValueError, match="Viewer"):
            check_heads(db, "run", "other", {"one": "rev"})
        with pytest.raises(ValueError, match="heads"):
            check_heads(db, "run", "one", {"one": "other"})
        db.execute("UPDATE branch_saved_revisions SET payload_json='other'")
        with pytest.raises(ValueError, match="content"):
            check_revisions(db, "run", [revision])
        with pytest.raises(ValueError, match="count"):
            check_revisions(db, "run", [])


def test_one_exact_restore_receipt_binds_download_and_branches():
    archive = SimpleNamespace(
        raw_digest="digest", run=SimpleNamespace(run_id="r", viewer_branch_id="b"),
        envelope=SimpleNamespace(selected_branch_id="b", selected_head_revision_id="v"),
        branches=[SimpleNamespace(branch_id="b")], revisions=[SimpleNamespace(revision_id="v")],
    )
    receipt = {
        "schema_version": "run_branch_archive_restore_receipt.v1",
        "command_id": "id", "preview_fingerprint": "review", "archive_digest": "digest",
        "run_id": "r", "viewer_branch_id": "b", "selected_branch_id": "b",
        "saved_head_revision_id": "v", "restored_branch_ids": ["b"],
        "restored_revision_ids": ["v"],
    }
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE run_branch_archive_receipts(command_id, archive_digest, "
                   "preview_fingerprint, result_json)")
        insert = "INSERT INTO run_branch_archive_receipts VALUES ('id','digest','review',?)"
        db.execute(insert, (json.dumps(receipt),))
        assert restore_receipt(db, archive) == "id"
        receipt["restored_branch_ids"] = ["other"]
        db.execute("UPDATE run_branch_archive_receipts SET result_json=?", (json.dumps(receipt),))
        with pytest.raises(ValueError, match="restored_branch_ids"):
            restore_receipt(db, archive)
        db.execute(insert, (json.dumps(receipt),))
        with pytest.raises(ValueError, match="one receipt"):
            restore_receipt(db, archive)


def test_checkpoint_component_cannot_pass_on_junit_and_sqlite_alone(tmp_path):
    root, _ = semantic_fixture(tmp_path, CHECKPOINT)
    with pytest.raises(ValueError, match="Checkpoint download missing"):
        validate_component(root / "result.json", SHA)


def test_checkpoint_matches_both_viewers_three_revisions_and_restore_audit():
    from beta_engine.domain.run_branch_archive import FULL_RUN_SCOPE

    checkpoint = SimpleNamespace(
        branch_id="owner", viewer_branch_id="fork", saved_revision_id="before",
        target_saved_revision_id="initial", restore_saved_revision_id="after", checkpoint_id="id",
    )
    audit = SimpleNamespace(saved_revision_id="after", event_kind="branch_restored",
                            payload_json='{"checkpoint_id":"id"}')
    archive = SimpleNamespace(
        envelope=SimpleNamespace(scope=FULL_RUN_SCOPE), run=SimpleNamespace(viewer_branch_id="owner"),
        branches=[SimpleNamespace(branch_id="owner", saved_head_revision_id="after"),
                  SimpleNamespace(branch_id="fork", saved_head_revision_id="initial")],
        revisions=[SimpleNamespace(revision_id="initial"),
                   SimpleNamespace(revision_id="before", parent_revision_id="initial"),
                   SimpleNamespace(revision_id="after", kind="branch_restore", parent_revision_id="before")],
        checkpoints=[checkpoint], audits=[audit],
    )
    assert check_checkpoint_graph(archive) == {"owner": "after", "fork": "initial"}
    checkpoint.target_saved_revision_id = "before"
    with pytest.raises(ValueError, match="distinct retained revisions"):
        check_checkpoint_graph(archive)
    checkpoint.target_saved_revision_id = "initial"
    audit.payload_json = '{"checkpoint_id":"another"}'
    with pytest.raises(ValueError, match="checkpoint_id"):
        check_checkpoint_graph(archive)
    checkpoint.viewer_branch_id = "owner"
    with pytest.raises(ValueError, match="previous Viewer"):
        check_checkpoint_graph(archive)
    archive.checkpoints.clear()
    with pytest.raises(ValueError, match="exactly one"):
        check_checkpoint_graph(archive)


def test_checkpoint_and_audit_in_target_must_match_every_saved_field():
    archive = SimpleNamespace(
        run=SimpleNamespace(run_id="r"),
        checkpoints=[SimpleNamespace(model_dump=lambda: {"checkpoint_id": "id", "content_hash": "h"})],
        audits=[SimpleNamespace(model_dump=lambda: {"audit_event_id": "e", "payload_json": "{}"})],
    )
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE branch_saved_revision_checkpoints(run_id, checkpoint_id, content_hash);
            CREATE TABLE branch_revision_audit_events(run_id, audit_event_id, payload_json);
            INSERT INTO branch_saved_revision_checkpoints VALUES ('r','id','h');
            INSERT INTO branch_revision_audit_events VALUES ('r','e','{}');
        """)
        check_checkpoint_rows(db, archive)
        db.execute("UPDATE branch_revision_audit_events SET payload_json='changed'")
        with pytest.raises(ValueError, match="payload_json"):
            check_checkpoint_rows(db, archive)
        db.execute("UPDATE branch_saved_revision_checkpoints SET content_hash='changed'")
        with pytest.raises(ValueError, match="content_hash"):
            check_checkpoint_rows(db, archive)
        db.execute("DELETE FROM branch_saved_revision_checkpoints")
        with pytest.raises(ValueError, match="count"):
            check_checkpoint_rows(db, archive)


def test_selected_success_never_approves_the_missing_full_or_custom_scope(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.calendar_rows()
    for key in GAPS:
        row = run.rows[key]
        assert row["component_status"] == "passed" and row["status"] == "blocked"
        assert row["scope_complete"] is False
        assert row["remaining_scope"]["remaining_requirements"]
    assert run.rows["export_compact"]["status"] == "passed"
    assert run.finish() == 0
    assert run.report["gate"]["release_approved"] is False


@pytest.mark.parametrize("identity", (*API_IDS, CHECKPOINT, *BROWSERS))
@pytest.mark.parametrize("state", ["missing", "failed"])
def test_no_cross_credit_between_scopes(tmp_path, monkeypatch, identity, state):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.report["component_results"][identity] = {"status": state}
    run.calendar_rows()
    for row_id, components in EXPORT_ROWS.items():
        row = run.rows[row_id]
        if identity in components:
            assert not row["evidence_validated"]
            assert row["status"] == ("failed" if state == "failed" else
                                     "blocked" if row_id in GAPS else "pending")
        else:
            assert row["evidence_validated"]
    assert run.finish() == 1
    assert run.report["gate"]["release_approved"] is False
