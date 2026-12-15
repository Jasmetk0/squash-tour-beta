"""Two real closed seasons on an explicitly opted-in Saved v2 Run: Save, restart, Restore.

Runs the unchanged wide two-season acceptance scenario of
``test_native_season_archive_wide.py`` (every week and both Season Transitions over
HTTP/SQLite, real MatchEngine matches, an explicit Save after every operation,
archive and comparison reads, explicit horizon extension, cold restart) with
``BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2``. It then checks that the Run really
is stored as v2, restores an earlier Saved Revision, Saves a further Week
Transition on the restored state, and requires a cold restart to read exactly the
same inspection and history.

W6 is the fast variant; W52/W61/W80 are ``long_season`` (dedicated CI jobs).
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.saved_v2_store import (
    ENVELOPE_PREFIX,
    FORMAT,
    sha256_hex,
)
from tests.api import test_native_season_archive_wide as wide
from tests.api.test_calendar_population_sporting_checkpoint import restore
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke

def _lineage(path):
    """Branch lineage metadata (oldest first) read directly from SQLite.

    Only selects a Restore target and compares identities; product reads are
    exercised through the HTTP inspection. (A full validated history read of a
    two-season W61 Run costs ~160 s and ~10 GiB for v1 and v2 alike, measured;
    that pre-existing read cost is not part of this storage check.)
    """
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + '?mode=ro', uri=True)) as connection:
        head = connection.execute(
            "SELECT saved_head_revision_id FROM run_branches WHERE branch_id='branch'").fetchone()[0]
        rows = {rid: (rid, seq, parent, digest) for rid, seq, parent, digest in connection.execute(
            "SELECT revision_id, sequence, parent_revision_id, content_hash FROM branch_saved_revisions "
            "WHERE run_id='run'")}
    lineage, current = [], head
    while current is not None:
        # Each revision can be visited once. A missing or cyclic link must
        # fail before Restore, even when Python assertions are disabled.
        if current not in rows:
            raise AssertionError(f"Missing or repeated Saved revision: {current}")
        revision = rows.pop(current)
        lineage.append(revision)
        current = revision[2]
    return lineage[::-1]


@pytest.mark.pr_critical
@pytest.mark.parametrize("oldest_parent", [None, "r1", "r2", "r3", "missing"])
def test_restore_target_lineage_is_finite_and_complete(tmp_path, oldest_parent):
    """Synthetic SQLite metadata isolates the harness from the real HTTP acceptance."""
    path = tmp_path / "lineage.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE run_branches (branch_id, saved_head_revision_id);
            CREATE TABLE branch_saved_revisions (
                run_id, revision_id, sequence, parent_revision_id, content_hash
            );
            INSERT INTO run_branches VALUES ('branch', 'r3');
        """)
        db.executemany("INSERT INTO branch_saved_revisions VALUES ('run', ?, ?, ?, ?)", [
            ("r1", 1, oldest_parent, "a"), ("r2", 2, "r1", "b"), ("r3", 3, "r2", "c"),
        ])
        db.commit()
    before = path.read_bytes()
    if oldest_parent is None:
        assert _lineage(path) == [("r1", 1, None, "a"), ("r2", 2, "r1", "b"), ("r3", 3, "r2", "c")]
    else:
        with pytest.raises(AssertionError, match="Missing or repeated Saved revision"):
            _lineage(path)
    assert path.read_bytes() == before


def _assert_v2_storage(path):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + '?mode=ro', uri=True)) as connection:
        assert connection.execute("SELECT run_id, storage_format FROM run_saved_storage_formats").fetchall() \
            == [("run", FORMAT)]
        revisions = 0
        for (text,) in connection.execute("SELECT payload_json FROM branch_saved_revisions WHERE run_id='run'"):
            assert text.startswith(ENVELOPE_PREFIX)
            revisions += 1
        assert revisions > 20
        count = size = 0
        for digest, body in connection.execute("SELECT digest, body FROM saved_revision_nodes WHERE run_id='run'"):
            assert sha256_hex(body) == digest
            count += 1
            size += len(body)
        assert count
        return revisions, size


def _recorded_history(path):
    """Retain the small v2 envelopes and metadata. Never collect the node bodies."""
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = tuple(dict(row) for row in db.execute(
            "SELECT * FROM branch_saved_revisions WHERE run_id='run' ORDER BY sequence, revision_id"
        ))
        nodes = frozenset(row[0] for row in db.execute("SELECT digest FROM saved_revision_nodes WHERE run_id='run'"))
    return rows, nodes


def _check_restore_history(before, after, target, final_head):
    """A Restore and one explicit Save must preserve the entire existing prefix."""
    old, old_nodes = before
    rows, nodes = after
    assert len(rows) == len(old) + 2
    assert rows[:-2] == old, "A previously Saved revision changed"
    assert old_nodes <= nodes, "A pre-Restore content node disappeared"
    previous, restored, saved = rows[-3:]
    assert restored["branch_id"] == saved["branch_id"] == "branch"
    assert restored["kind"] == "branch_restore" and saved["kind"] == "calendar_tour_authority"
    assert restored["parent_revision_id"] == previous["revision_id"]
    assert saved["parent_revision_id"] == restored["revision_id"]
    assert restored["sequence"] == previous["sequence"] + 1
    assert saved["sequence"] == restored["sequence"] + 1
    assert saved["revision_id"] == final_head
    receipt = json.loads(restored["change_summary_json"])
    assert receipt["kind"] == "branch_restore"
    assert receipt["target_saved_revision_id"] == target
    assert receipt["previous_head_revision_id"] == previous["revision_id"]


def _example_revision(number, kind, summary=None):
    return {
        "sequence": number, "revision_id": f"r{number}", "branch_id": "branch",
        "parent_revision_id": f"r{number - 1}" if number > 1 else None,
        "kind": kind, "change_summary_json": json.dumps(summary or {}),
        "content_hash": f"hash-{number}", "payload_json": f"envelope-{number}",
    }


@pytest.mark.pr_critical
@pytest.mark.parametrize(("index", "changes"), [
    (0, {"content_hash": "different"}),
    (0, {"payload_json": "other envelope"}),
    (1, {"change_summary_json": "{} "}),
    (2, {"kind": "calendar_tour_authority"}),
    (2, {"branch_id": "other"}),
    (2, {"parent_revision_id": "r1"}),
    (2, {"sequence": 7}),
    (3, {"revision_id": "wrong-head"}),
    (3, {"kind": "branch_restore"}),
    (3, {"parent_revision_id": "r1"}),
    (3, {"sequence": 8}),
])
def test_restore_prefix_rejects_rewrites_even_with_the_same_count(index, changes):
    before, after = _example_history()
    _check_restore_history(before, after, "r1", "r4")
    rows, nodes = after
    altered = list(rows)
    altered[index] = rows[index] | changes
    with pytest.raises(AssertionError):
        _check_restore_history(before, (tuple(altered), nodes), "r1", "r4")


def _example_history():
    original = (_example_revision(1, "initial_run_creation"), _example_revision(2, "calendar_tour_authority"))
    receipt = {"kind": "branch_restore", "target_saved_revision_id": "r1", "previous_head_revision_id": "r2"}
    updated = (*original, _example_revision(3, "branch_restore", receipt), _example_revision(4, "calendar_tour_authority"))
    return (original, frozenset({"a", "b"})), (updated, frozenset({"a", "b", "c"}))


@pytest.mark.pr_critical
def test_restore_prefix_rejects_node_substitution_and_the_wrong_target():
    before, after = _example_history()
    with pytest.raises(AssertionError, match="content node"):
        _check_restore_history(before, (after[0], frozenset({"a", "x", "c"})), "r1", "r4")
    with pytest.raises(AssertionError):
        _check_restore_history(before, after, "r2", "r4")


def _in_fresh_process(target, *args):
    """Run one phase in a NEW interpreter (a real restart; also keeps the
    in-process growth of repeated server lifetimes, which v1 shows as well,
    out of the measured phases)."""
    import multiprocessing

    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    with receiver, sender:
        child = context.Process(target=_phase, args=(sender, target, *args))
        child.start()
        sender.close()
        try:
            result = receiver.recv()
        except (EOFError, OSError) as exc:
            child.join()
            raise AssertionError(
                f"Saved v2 phase {target.__name__} exited without a result (exit {child.exitcode})"
            ) from exc
        child.join()
        assert child.exitcode == 0 and result[0] == "ok", result
    return result[1]


def _phase(sender, target, *args):
    import traceback

    os.environ[ENVIRONMENT_VARIABLE] = "saved_v2"
    with sender:
        try:
            result = target(*args)
        except BaseException:
            # Keep the traceback in the parent and the failing child exit code.
            sender.send(("error", traceback.format_exc()))
            raise
        sender.send(("ok", result))


@pytest.mark.pr_critical
def test_saved_v2_phase_reports_the_child_traceback():
    with pytest.raises(AssertionError, match="ValueError.*invalid literal"):
        _in_fresh_process(int, "not-an-integer")


def test_saved_v2_phase_reports_child_exit_without_a_message():
    import os

    with pytest.raises(AssertionError, match=r"exited without a result \(exit 17\)"):
        _in_fresh_process(os._exit, 17)


def test_saved_v2_restore_recaptures_tour_with_the_authenticated_target(tmp_path, monkeypatch):
    from beta_engine.infrastructure.db import calendar_tour

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    path = tmp_path / "restore-tour-prefix.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        repository = wide.ready(server, 6)
        target_id = _lineage(path)[-2][0]
        target = repository.get_branch_saved_revision(revision_id=target_id)
        target_tour = target.payload["content"][calendar_tour.COMPONENT_KEY]
        capture = calendar_tour.capture_tour
        prefixes = []

        def track_capture(*args, **kwargs):
            prefixes.append(kwargs["_authenticated_prefix"])
            return capture(*args, **kwargs)

        monkeypatch.setattr(calendar_tour, "capture_tour", track_capture)
        restored = restore(server, target_id)
        assert restored["payload"]["content"][calendar_tour.COMPONENT_KEY] == target_tour
        assert len(prefixes) == 1
        assert prefixes[0] is not None
        assert prefixes[0].schema_version == "calendar_tour_authority.v5"
        assert prefixes[0].fingerprint == target_tour["fingerprint"]


@pytest.mark.pr_critical
def test_save_inspection_rejects_another_saved_head(monkeypatch):
    from tests.api import test_calendar_tour_flow as tour

    views = iter((
        {"saved": False, "draft_version": 1, "tour_fingerprint": "c" * 64},
        {"saved": True, "saved_head_revision_id": "unexpected"},
    ))
    monkeypatch.setattr(tour, "inspect", lambda _: next(views))
    monkeypatch.setattr(tour, "tour_url", lambda _: "/tour")
    receipt = {"schema_version": "calendar_tour_save_receipt.v1", "saved_revision": {"revision_id": "expected"}}
    monkeypatch.setattr(tour, "_request", lambda *_: (201, receipt))
    with pytest.raises(AssertionError):
        tour.save_tour_and_inspect(None)


@pytest.mark.pr_critical
@pytest.mark.parametrize(("read", "damage"), [
    (0, None),
    (2, {"saved": False}),
    (2, {"state": {"week": {"season_index": 0, "week": 4}}}),
    (2, {"saved_head_revision_id": "unexpected"}),
    (3, {"saved_head_revision_id": "unexpected"}),
    (3, {"tour_fingerprint": "different"}),
    (3, {"checkpoint_fingerprint": "different"}),
])
def test_clock_and_next_command_take_independent_reads(monkeypatch, read, damage):
    """Component control for the wide harness. Real acceptance runs separately."""
    from copy import deepcopy

    def position(season, week):
        return {
            "saved": True,
            "state": {"week": {"season_index": season, "week": week}},
            "saved_head_revision_id": f"head-{season}-{week}",
            "tour_fingerprint": "tour",
            "checkpoint_fingerprint": "checkpoint",
        }

    # The receipt-bound W5 view is read 1. Visit and the next command must
    # each ask independently and reject a changed response before Preview.
    prefix = position(0, 4)
    w5 = position(0, 5)
    w6 = position(0, 6)
    boundary = position(1, 1)
    replies = [prefix, w5, w5, w6, w6, boundary]
    if damage is not None:
        replies[read - 1] = w5 | damage
    saved = iter([w5, w6, boundary])
    commands = []
    visits = []
    monkeypatch.setattr(wide, "inspect", lambda _: deepcopy(replies.pop(0)))
    monkeypatch.setattr(wide, "save_tour_and_inspect", lambda _: ({}, deepcopy(next(saved))))
    monkeypatch.setattr(wide, "execute", lambda _, cmd: commands.append(cmd["expected_saved_head"]))
    if damage is not None:
        with pytest.raises(AssertionError, match="between post-Save inspections"):
            wide.run_to_season_end(None, 6, visits)
        assert commands == ["head-0-4"]
        assert visits == ([(0, 5)] if read == 3 else [])
    else:
        wide.run_to_season_end(None, 6, visits)
        assert not replies
        assert commands == ["head-0-4", "head-0-5", "head-0-6"]
        assert visits == [(0, 5), (0, 6), (1, 1)]


@pytest.mark.pr_critical
@pytest.mark.parametrize("operation", ["editions", "closing", "planning"])
def test_wide_helper_boundaries_reject_a_different_head_before_preview(monkeypatch, operation):
    saved = {"saved": True, "saved_head_revision_id": "expected"}
    monkeypatch.setattr(wide, "inspect", lambda _: saved | {"saved_head_revision_id": "other"})
    with pytest.raises(AssertionError, match="between post-Save inspections"):
        if operation == "editions":
            wide.play_season_editions(None, ("a", "b"), saved=saved)
        if operation == "closing":
            wide.run_to_season_end(None, 6, [], saved=saved)
        if operation == "planning":
            wide._plan_second_season(None, 6, [], saved)


def _scenario(directory, width):
    # Unchanged acceptance scenario: all Saves, archive/comparison, extension, restart.
    wide.test_two_closed_seasons_archive_compare_extend_and_restart(Path(directory), width)


def _restore_and_save(path, target):
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        repository = server.app.state.runtime.repository
        target_payload = repository.get_branch_saved_revision(revision_id=target).payload
        restored = restore(server, target)
        content = restored["payload"]["content"]
        for key in ("calendar_player_sporting_checkpoint", "calendar_tour_authority"):
            assert content[key] == target_payload["content"][key], key
        view = inspect(server)
        assert view["saved"] and view["saved_head_revision_id"] == restored["revision_id"]
        execute(server, command(view, "transition", name="after-v2-restore"))
        receipt = save_tour(server)
        final = inspect(server)
        assert final["saved"] and final["saved_head_revision_id"] == receipt["revision_id"]
        return json.dumps(final, sort_keys=True)


def _restarted_inspection(path):
    with ApiServer(database_url=f"sqlite:///{path}") as restarted:
        return json.dumps(inspect(restarted), sort_keys=True)


@pytest.mark.parametrize("width", [
    pytest.param(6, id="w6"),
    pytest.param(52, id="w52", marks=pytest.mark.long_season),
    pytest.param(61, id="w61", marks=pytest.mark.long_season),
    pytest.param(80, id="w80", marks=pytest.mark.long_season),
])
def test_saved_v2_two_closed_seasons_save_restart_restore(tmp_path, width):
    _in_fresh_process(_scenario, str(tmp_path), width)
    path = tmp_path / "wide-archive.sqlite"
    revisions, node_bytes = _assert_v2_storage(path)
    lineage = _lineage(path)
    assert len(lineage) == revisions
    # lineage[-1] is the extension, [-2] the second Season Transition, [-3] the
    # transition to Week W and [-4] the transition to Week W-1 of the second
    # season (its Editions are terminal, so a Week Transition is legal).
    if fixture_dir := os.environ.get("SAVED_V2_RESTORE_FIXTURE_DIR"):
        destination = Path(fixture_dir)
        destination.mkdir(parents=True, exist_ok=True)
        with (
            closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as source,
            closing(sqlite3.connect(destination / "before-restore.sqlite")) as copy,
        ):
            source.backup(copy)
        (destination / "restore-target.json").write_text(
            json.dumps({"width": width, "target_revision_id": lineage[-4][0]}) + "\n",
            encoding="utf-8",
        )
    before = _recorded_history(path)
    target = lineage[-4][0]
    final = _in_fresh_process(_restore_and_save, str(path), target)
    final_lineage = _lineage(path)
    final_head = json.loads(final)["saved_head_revision_id"]
    assert final_lineage[-1][0] == final_head
    assert final_lineage[:-2] == lineage
    appended = _recorded_history(path)
    _check_restore_history(before, appended, target, final_head)
    assert _in_fresh_process(_restarted_inspection, str(path)) == final
    assert _lineage(path) == final_lineage
    assert _recorded_history(path) == appended
    after, _ = _assert_v2_storage(path)
    assert after == revisions + 2
    print(json.dumps({"width": width, "revisions": after, "node_body_bytes": node_bytes,
                      "sqlite_bytes": path.stat().st_size}))
