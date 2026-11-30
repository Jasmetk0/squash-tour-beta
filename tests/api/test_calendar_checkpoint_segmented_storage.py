"""Opt-in segmented live v13 checkpoint storage (#1951) over real HTTP/SQLite.

Every scenario starts from the genuinely produced global-slot Run
(``prepared_slots``), runs the production API in-process (uvicorn) and checks
the actual SQLite rows. The monolithic arm (variable unset) is the reference.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke

ENV = "BETA_ENGINE_LIVE_CHECKPOINT_STORAGE"


def _engine(path):
    from beta_engine.infrastructure.db.engine import DatabaseSettings, create_sqlite_engine
    from beta_engine.infrastructure.db.models import Base

    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{path}"))
    Base.metadata.create_all(engine)
    return engine


def live(path):
    from sqlalchemy.orm import sessionmaker
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint_storage import read_live_row

    engine = _engine(path)
    try:
        with sessionmaker(engine).begin() as session:
            return read_live_row(session, run_id="run", branch_id="branch")
    finally:
        engine.dispose()


def convert(path, to):
    from sqlalchemy.orm import sessionmaker
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint_storage import convert_live_checkpoint

    engine = _engine(path)
    try:
        with sessionmaker(engine).begin() as session:
            return convert_live_checkpoint(session, run_id="run", branch_id="branch", to=to)
    finally:
        engine.dispose()


def saved_history(path):
    with sqlite3.connect(path) as db:
        head = db.execute("SELECT saved_head_revision_id FROM run_branches WHERE branch_id='branch'").fetchone()[0]
        rows = db.execute(
            "SELECT revision_id, parent_revision_id, sequence, kind, content_hash, payload_json"
            " FROM branch_saved_revisions ORDER BY sequence, revision_id").fetchall()
        nodes = db.execute("SELECT count(*) FROM saved_revision_nodes").fetchone()[0]
    digest = hashlib.sha256(repr(rows).encode()).hexdigest()
    return {"head": head, "revisions": len(rows), "digest": digest, "nodes": nodes}


def segment_rows(path):
    with sqlite3.connect(path) as db:
        return db.execute(
            "SELECT ordinal, kind, char_length, sha256 FROM calendar_player_sporting_checkpoint_segments"
            " WHERE run_id='run' AND branch_id='branch' ORDER BY ordinal").fetchall()


@pytest.fixture
def fixed_ids(monkeypatch):
    """The same persistence ID sequence in every arm (as the #1950 driver)."""
    import beta_engine.api.deps as deps

    def install(seed):
        counters = {}
        lock = threading.Lock()

        def factory(kind):
            with lock:
                counters[kind] = counters.get(kind, 0) + 1
                n = counters[kind]
            return f"{kind}-{hashlib.sha256(f'{seed}:{kind}:{n}'.encode()).hexdigest()[:32]}"

        monkeypatch.setattr(deps, "_new_product_entity_id", factory)
    return install


@pytest.fixture
def write_paths(monkeypatch):
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint_storage as storage

    paths = []
    original = storage.write_live_checkpoint

    def recorded(*args, **kwargs):
        stats = original(*args, **kwargs)
        paths.append(stats)
        return stats

    monkeypatch.setattr(storage, "write_live_checkpoint", recorded)
    return paths


def sequence(db, *, restart_check):
    """slot -> Inspect -> Save; restart; slot -> Save; confirms; Week Transition -> Inspect -> Save."""
    views = []
    with ApiServer(database_url=db) as server:
        execute(server, command(inspect(server), "next-slot", name="seg-slot-1"))
        views.append(inspect(server))
        save_tour(server)
        before_restart = inspect(server)
    with ApiServer(database_url=db) as server:
        first = inspect(server)
        restart_check(before_restart, first)
        execute(server, command(first, "next-slot", name="seg-slot-2"))
        save_tour(server)
        for eid in ("parallel-a", "parallel-b"):
            execute(server, command(inspect(server), "confirm-result", name=eid + ":seg-confirm", edition_id=eid))
            save_tour(server)
        execute(server, command(inspect(server), "transition", name="seg-transition"))
        views.append(inspect(server))
        save_tour(server)
        views.append(inspect(server))
    return views


def test_segmented_arm_equals_monolithic_and_appends_only(tmp_path, prepared_slots, monkeypatch, fixed_ids, write_paths):
    arms = {}
    for arm, mode in (("A", None), ("B", "segmented")):
        path = tmp_path / f"{arm}.db"
        copy_database(prepared_slots, path)
        convert(path, "monolithic")  # the same old-layout start in both arms
        if mode:
            monkeypatch.setenv(ENV, mode)
            stats = convert(path, "segmented")  # explicit conversion of the copy
            assert stats["path"] == "full" and stats["layout"] == "segmented"
        else:
            monkeypatch.delenv(ENV, raising=False)
        fixed_ids("segmented-ab")
        write_paths.clear()

        def restart_check(before, after):
            assert after == before

        views = sequence(f"sqlite:///{path}", restart_check=restart_check)
        arms[arm] = {"views": views, "history": saved_history(path), "live": live(path),
                     "paths": [dict(p) for p in write_paths], "segments": segment_rows(path)}
    a, b = arms["A"], arms["B"]
    # Same results, rankings, Saved history (content hashes and canonical bytes)
    assert a["views"] == b["views"]
    assert a["history"] == b["history"]
    assert b["live"].payload_json == a["live"].payload_json
    assert b["live"].fingerprint == a["live"].fingerprint
    assert a["live"].manifest is None and a["segments"] == []
    assert b["live"].manifest is not None and len(b["segments"]) == len(b["live"].manifest.digests)
    # Default arm never touches the new layout; segmented arm never rewrites history.
    assert {p["layout"] for p in a["paths"]} <= {"monolithic"}
    assert b["paths"] and {p["path"] for p in b["paths"]} <= {"append", "suffix"}
    assert all(p["segments_written"] <= 2 for p in b["paths"])
    rows = b["views"][-1]["state"]["rankings"][-1]["rows"]
    assert sorted(r["points"] for r in rows) == [30, 30, 30, 30, 60, 60, 100, 100]


def test_rollback_between_segment_and_header_and_exact_retry(tmp_path, prepared_slots, monkeypatch):
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint_storage as storage

    path = tmp_path / "rollback.db"
    copy_database(prepared_slots, path)
    monkeypatch.setenv(ENV, "segmented")
    convert(path, "segmented")
    before, before_rows = live(path), segment_rows(path)
    armed = {"on": True}

    def fail(name):
        if armed["on"] and name == "after_checkpoint_segments_write":
            armed["on"] = False
            raise ValueError("injected failure between segment rows and header")

    monkeypatch.setattr(storage, "_fault_injection_point", fail)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        view = inspect(server)
        cmd = command(view, "next-slot", name="rollback-slot")
        status, preview = _request("POST", tour_url(server) + "/preview", cmd)
        assert status == 200
        request = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                   "explicit_confirmation": True}
        status, _ = _request("POST", tour_url(server) + "/execute", request)
        assert status != 201 and not armed["on"]
        assert inspect(server) == view
        assert live(path).payload_json == before.payload_json and segment_rows(path) == before_rows
        # The real command after the rollback, then an exact retry: one append only.
        status, result = _request("POST", tour_url(server) + "/execute", request)
        assert status == 201
        after_rows = segment_rows(path)
        assert after_rows[:len(before_rows)] == before_rows and len(after_rows) == len(before_rows) + 1
        assert _request("POST", tour_url(server) + "/execute", request) == (201, result)
        assert segment_rows(path) == after_rows
        saved = save_tour(server)
        status, again = _request("POST", tour_url(server) + "/save", {
            "expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"]})
        assert status == 409
        assert inspect(server)["saved_head_revision_id"] == saved["revision_id"]


def test_concurrent_reader_keeps_its_complete_snapshot(tmp_path, prepared_slots, monkeypatch):
    from sqlalchemy import text
    from sqlalchemy.orm import sessionmaker
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint_storage import read_live_row

    path = tmp_path / "reader.db"
    copy_database(prepared_slots, path)
    monkeypatch.setenv(ENV, "segmented")
    convert(path, "segmented")
    before = live(path)
    engine = _engine(path)
    try:
        with ApiServer(database_url=f"sqlite:///{path}") as server, sessionmaker(engine)() as reader:
            reader.execute(text("BEGIN"))
            assert read_live_row(reader, run_id="run", branch_id="branch").payload_json == before.payload_json
            execute(server, command(inspect(server), "next-slot", name="reader-slot"))
            # Committed meanwhile: the open reader still sees one complete old snapshot.
            held = read_live_row(reader, run_id="run", branch_id="branch")
            assert held.payload_json == before.payload_json and held.manifest == before.manifest
            reader.rollback()
            after = read_live_row(reader, run_id="run", branch_id="branch")
            assert after.manifest.digests[:-1] == before.manifest.digests
            assert after.payload_json.startswith(before.payload_json[:-2])
    finally:
        engine.dispose()


def test_disable_after_incremental_write_never_reverts_and_monolithic_way_back(tmp_path, prepared_slots, monkeypatch):
    path = tmp_path / "disable.db"
    copy_database(prepared_slots, path)
    monkeypatch.setenv(ENV, "segmented")
    convert(path, "segmented")
    db = f"sqlite:///{path}"
    with ApiServer(database_url=db) as server:
        execute(server, command(inspect(server), "next-match", name="disable-first"))  # suffix/append
        execute(server, command(inspect(server), "next-match", name="disable-second"))  # replaces last slot
        save_tour(server)
        expected = inspect(server)
    written = live(path)
    monkeypatch.delenv(ENV)  # option switched off after incremental writes
    with ApiServer(database_url=db) as server:
        assert inspect(server) == expected  # never an older monolithic state
        execute(server, command(inspect(server), "next-slot", name="disable-rest"))
        save_tour(server)
        continued = inspect(server)
    kept = live(path)
    assert kept.manifest is not None and kept.manifest.digests[:len(written.manifest.digests) - 1] == written.manifest.digests[:-1]
    monkeypatch.setenv(ENV, "monolithic")  # the explicit, tested way back
    with ApiServer(database_url=db) as server:
        assert inspect(server) == continued
        execute(server, command(inspect(server), "next-slot", name="disable-finals"))
        save_tour(server)
        final = inspect(server)
    back = live(path)
    assert back.manifest is None and segment_rows(path) == []
    monkeypatch.delenv(ENV)
    with ApiServer(database_url=db) as server:
        assert inspect(server) == final


def test_restore_and_fork_keep_independent_histories(tmp_path, prepared_slots, monkeypatch):
    from tests.api.test_calendar_population_sporting_checkpoint import restore
    from tests.api.test_native_fork_public_continuation import Tour, fork

    path = tmp_path / "restore-fork.db"
    copy_database(prepared_slots, path)
    monkeypatch.setenv(ENV, "segmented")
    convert(path, "segmented")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        first, request = execute(server, command(inspect(server), "next-match", name="rf-first"))
        saved = save_tour(server)
        accepted, accepted_view = live(path), inspect(server)
        execute(server, command(inspect(server), "next-slot", name="rf-rest"))
        save_tour(server)
        restore(server, saved["revision_id"])
        restored = live(path)
        # Restore installs the Saved value (mapping keys sorted), in either
        # layout; compare the value and its canonical fingerprint, not bytes.
        from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json
        assert restored.fingerprint == accepted.fingerprint and restored.manifest is not None
        assert parse_checkpoint_json(restored.payload_json) == parse_checkpoint_json(accepted.payload_json)
        assert inspect(server)["next_slot"] == accepted_view["next_slot"]
        assert _request("POST", tour_url(server) + "/execute", request) == (201, first)
        created = fork(server, saved["revision_id"], name="Segmented source fork")
        target = Tour(server, created["branch_id"])
        target.execute("next-slot", "rf-fork-rest")
        target.save()
        # The fork owns its own state; the source segments are untouched.
        assert live(path).payload_json == restored.payload_json
        execute(server, command(inspect(server), "next-slot", name="rf-source-rest"))
        save_tour(server)
        assert inspect(server)["next_slot"]["number"] == 5
        assert target.view()["next_slot"]["number"] == 5


@pytest.mark.parametrize("damage", ["corrupt", "rehashed", "missing", "reordered", "foreign", "orphan"])
def test_damaged_segments_fail_closed_in_a_fresh_process(tmp_path, prepared_slots, monkeypatch, damage):
    path = tmp_path / f"{damage}.db"
    copy_database(prepared_slots, path)
    monkeypatch.setenv(ENV, "segmented")
    convert(path, "segmented")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        execute(server, command(inspect(server), "next-slot", name="damage-slot"))
        save_tour(server)
    with sqlite3.connect(path) as db:
        table = "calendar_player_sporting_checkpoint_segments"
        last = db.execute(f"SELECT max(ordinal) FROM {table}").fetchone()[0]
        if damage == "corrupt":
            db.execute(f"UPDATE {table} SET payload_json = replace(payload_json, '\"', ' ') WHERE ordinal = 1")
        elif damage == "rehashed":
            text_ = db.execute(f"SELECT payload_json FROM {table} WHERE ordinal = 1").fetchone()[0]
            changed = text_.replace('"', " ", 1)
            db.execute(f"UPDATE {table} SET payload_json = ?, sha256 = ?, char_length = ? WHERE ordinal = 1",
                       (changed, hashlib.sha256(changed.encode()).hexdigest(), len(changed)))
        elif damage == "missing":
            db.execute(f"DELETE FROM {table} WHERE ordinal = ?", (last,))
        elif damage == "reordered":
            db.execute(f"UPDATE {table} SET ordinal = -1 WHERE ordinal = ?", (last,))
            db.execute(f"UPDATE {table} SET ordinal = ? WHERE ordinal = ?", (last, last - 1))
            db.execute(f"UPDATE {table} SET ordinal = ? WHERE ordinal = -1", (last - 1,))
        elif damage == "foreign":
            db.execute(f"UPDATE {table} SET branch_id = 'other' WHERE ordinal = ?", (last,))
        else:  # segments left beside a monolithic row
            header = json.loads(db.execute("SELECT payload_json FROM calendar_player_sporting_checkpoints").fetchone()[0])
            assert header["segment_count"] == last + 1
            db.execute("UPDATE calendar_player_sporting_checkpoints SET payload_json = '{\"schema_version\":\"x\"}'")
    with pytest.raises(ValueError):
        live(path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        status, _ = _request("GET", tour_url(server))
        assert status != 200
