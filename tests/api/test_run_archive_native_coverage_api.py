"""Actual full native Run archive vs independently recovered SQLite backup.

The existing cold importer is the authority for archive activation. This
diagnostic records physical coverage differences without granting permission
to replace a live native Run.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_branch_archive import Archive, FULL_RUN_FORMAT, FULL_RUN_SCOPE
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.sqlite_safety_backup import (
    DATABASE_FILENAME, create_sqlite_safety_backup, restore_sqlite_safety_backup,
)
from tests.api.test_calendar_native_birth_week_execution import sign_prospects
from tests.api.test_calendar_tour_flow import setup
from tests.api.test_full_run_archive_api import _full_archive_bytes
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_run_branch_archive_api import confirm, upload_preview
from tests.api.test_run_restore_preparation_api import _delete_database, _follow, _inventory
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.run_archive_native_coverage import (
    branch_history, stable_tour_view, stored_replay, write_native_coverage,
)
from tests.support.run_branch_archive_http import ColdApiServer
from tests.support.sqlite_safety_backup import read_physical_database

pytestmark = pytest.mark.smoke


def _author_ranked_native_fork(server):
    clock = RunCalendar(7, 1, 2030, 3)
    repository, _ = setup(server, clock, 4)
    signed = sign_prospects(server, repository, clock)
    created = fork(server, signed["revision_id"])
    branch_id = created["branch_id"]
    tour = Tour(server, branch_id)
    tour.advance("archive-coverage-birth")
    entrants = tour.configure("archive-coverage-cup")
    played, _ = tour.execute("play", "archive-coverage-play", edition_id="archive-coverage-cup")
    assert len(played["played"]["match_ids"]) == 3
    assert "born-native-15" in entrants
    tour.save()
    matches = tour.view()["edition_evidence"]["archive-coverage-cup"]["matches"]
    assert len(matches) == 3
    match_ids = [match["match_id"] for match in matches]
    tour.execute("confirm-result", "archive-coverage-confirm", edition_id="archive-coverage-cup")
    tour.save()
    tour.advance("archive-coverage-publish")
    view = tour.view()
    assert sorted(row["points"] for row in view["state"]["rankings"][-1]["rows"]) == [30, 30, 60, 100]
    return repository, branch_id, match_ids


def _source_snapshot(server, directory, source, branch_id, match_ids):
    _follow(server, "run", False)
    branches = ("branch", branch_id)
    histories = {branch: branch_history(server, "run", branch) for branch in branches}
    views = {branch: Tour(server, branch).view() for branch in branches}
    replays = {match: stored_replay(server, "run", branch_id, match) for match in match_ids}
    before = read_physical_database(source)
    raw, preview = _full_archive_bytes(server, "run", branch_id)
    archive = Archive(raw)
    assert (archive.envelope.format, archive.envelope.scope) == (FULL_RUN_FORMAT, FULL_RUN_SCOPE)
    assert {row.branch_id for row in archive.branches} == set(branches)
    assert not preview["omitted_branch_ids"]
    assert {"run_prospect_source", "native_fork_runtime", "run_package_state"} <= set(
        preview["included_components"]
    )
    assert read_physical_database(source) == before
    (directory / "full-run.sqbranch").write_bytes(raw)
    descriptor = create_sqlite_safety_backup(source, directory / "backup")
    backup = directory / "backup" / DATABASE_FILENAME
    assert read_physical_database(source) == before
    assert read_physical_database(backup) == before
    (directory / "backup-descriptor.json").write_text(
        json.dumps(descriptor.to_dict(), sort_keys=True), encoding="utf-8",
    )
    source_inventory = _inventory(backup, "run").to_dict()
    (directory / "backup-inventory.json").write_text(
        json.dumps(source_inventory, indent=2, sort_keys=True), encoding="utf-8",
    )
    return raw, descriptor, before, histories, views, replays


def _assert_read_state(server, branch_id, histories, views, replays, *, cold_import):
    for branch, history in histories.items():
        assert branch_history(server, "run", branch) == history
        actual = Tour(server, branch).view()
        if cold_import:
            assert actual["draft_version"] == 0
            assert stable_tour_view(actual) == stable_tour_view(views[branch])
        else:
            assert actual == views[branch]
    for match, replay in replays.items():
        assert stored_replay(server, "run", branch_id, match) == replay


def _assert_portable_history(source_raw, cold_raw):
    source, cold = Archive(source_raw), Archive(cold_raw)
    assert cold.run == source.run
    assert cold.branches == source.branches
    assert cold.revisions == source.revisions
    assert cold.audits == source.audits
    assert cold.checkpoints == source.checkpoints
    assert cold.allocator == source.allocator


def _assert_report(report):
    assert report["comparison_only"] and not report["replacement_authorized"]
    owned = {row["table"]: row for row in report["tables"]}
    # This fixture deliberately includes local preferences. A portable Saved
    # archive is not the whole physical target backup.
    assert owned["run_follows"]["backup"]["row_count"] > 0
    assert owned["run_follows"]["archive_install"]["row_count"] == 0
    assert owned["run_follows"]["status"] == "different"
    # Mixed prospect ownership must be accounted for as evidence or a blocker;
    # neither a missing source nor a missing table may be treated as equality.
    evidence = report["tables"] + report["dependency_evidence"]
    assert any(
        row["table"] == "run_prospects" and row["backup"]
        and row["backup"]["row_count"] > 0 for row in evidence
    )
    assert any(row["status"] == "identical_physical_evidence" for row in report["tables"])


def test_native_ranked_fork_full_archive_and_backup_coverage(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source = tmp_path / "source.db"
    cold_database = tmp_path / "cold.db"
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        repository, branch_id, match_ids = _author_ranked_native_fork(server)
        raw, descriptor, before, histories, views, replays = _source_snapshot(
            server, tmp_path, source, branch_id, match_ids,
        )
    repository._engine.dispose()
    _delete_database(source)
    backup = tmp_path / "backup" / DATABASE_FILENAME
    restored = tmp_path / "restored"
    restore_sqlite_safety_backup(backup, restored, expected_descriptor=descriptor)
    restored_database = restored / DATABASE_FILENAME
    # Check complete raw data before application startup can repair anything.
    assert read_physical_database(restored_database) == before
    process_directory = tmp_path / "fresh-installation"
    process_directory.mkdir()
    with ColdApiServer(database_url=f"sqlite:///{restored_database}", directory=process_directory) as server:
        _assert_read_state(server, branch_id, histories, views, replays, cold_import=False)
    assert read_physical_database(restored_database) == before

    with ColdApiServer(database_url=f"sqlite:///{cold_database}", directory=process_directory) as server:
        empty = read_physical_database(cold_database)
        review = upload_preview(server, raw)
        assert review["can_restore"], review
        assert read_physical_database(cold_database) == empty
        status, receipt = confirm(server, raw, review, command_id="native-coverage-cold-install")
        assert status == 201, receipt
        assert set(receipt["restored_branch_ids"]) == {"branch", branch_id}
    installed = read_physical_database(cold_database)
    report = write_native_coverage(
        tmp_path / "coverage.json", restored_database, cold_database, "run", Archive(raw).raw_digest,
    )
    _assert_report(report)
    with ColdApiServer(database_url=f"sqlite:///{cold_database}", directory=process_directory) as server:
        assert confirm(server, raw, review, command_id="native-coverage-cold-install") == (201, receipt)
        _assert_read_state(server, branch_id, histories, views, replays, cold_import=True)
        cold_raw, _ = _full_archive_bytes(server, "run", branch_id)
        _assert_portable_history(raw, cold_raw)
    assert read_physical_database(cold_database) == installed
    assert hashlib.sha256(backup.read_bytes()).hexdigest() == descriptor.sha256
    assert (tmp_path / "full-run.sqbranch").read_bytes() == raw
    assert not source.exists()
