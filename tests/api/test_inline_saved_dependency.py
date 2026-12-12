"""One real inline SQLite Tour, including hostile changes between snapshots."""

import hashlib
import json
import sqlite3

import pytest
from sqlalchemy import text
from sqlalchemy.orm import defer

from beta_engine.api.deps import build_runtime
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db import native_fork_runtime_state as physical
from beta_engine.infrastructure.db.exact_text_digest import row_text_sha256
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
from tests.api.test_calendar_global_slots import copy_database

pytestmark = pytest.mark.smoke


@pytest.fixture
def inline(tmp_path, prepared_slots):
    path = tmp_path / "test.db"
    copy_database(prepared_slots, path)
    repo = build_runtime(database_url=f"sqlite:///{path}").repository
    with sqlite3.connect(path) as db:
        head, parent = db.execute(
            "SELECT revision_id,parent_revision_id FROM branch_saved_revisions "
            "ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
    assert head and parent
    return path, repo, parent


def test_deferred_text_matches_only_this_snapshot(inline):
    _, repo, parent = inline
    with repo._session_factory() as session, physical.native_read_proof_scope():
        session.execute(text("BEGIN"))
        row = session.get(
            BranchSavedRevisionModel,
            parent,
            options=[defer(BranchSavedRevisionModel.payload_json)],
        )
        digest = row_text_sha256(row, "payload_json")
        cache = physical._physical_read_cache(session)
        original = cache["physical_rows"][("run", parent)][9]
        assert physical.load_unloaded_saved_v2_text(session, row)
        assert row.payload_json is original
        assert digest == hashlib.sha256(original.encode()).digest()
        session.expire(row, ["payload_json"])
        session.execute(text("SAVEPOINT change_text"))
        session.execute(
            text(
                "UPDATE branch_saved_revisions SET payload_json=payload_json || ' ' WHERE revision_id=:parent"
            ),
            {"parent": parent},
        )
        assert not physical.load_unloaded_saved_v2_text(session, row)
        assert row_text_sha256(row, "payload_json") != digest
        session.execute(text("ROLLBACK TO change_text"))
        assert not physical.load_unloaded_saved_v2_text(session, row)
        assert row_text_sha256(row, "payload_json") == digest


def test_streamed_signature_matches_materialization_across_utf8_boundary(inline):
    path, repo, parent = inline
    payload = " " * (1024 * 1024 - 1) + "ř🎾\x00end"
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE branch_saved_revisions SET payload_json=? WHERE revision_id=?",
            (payload, parent),
        )
    with repo._session_factory() as session, physical.native_read_proof_scope():
        session.execute(text("BEGIN"))
        cache = physical._physical_read_cache(session)
        streamed = physical.read_physical_row(
            session, "run", parent, cache, dependency_only=True
        )
        assert isinstance(streamed[9], physical.StoredTextDigest)
        assert streamed[9].chars == len(payload)
        assert streamed[9].digest == hashlib.sha256(payload.encode()).digest()
        actual = physical.read_physical_row(session, "run", parent, cache)
        assert physical._materialized_row(session, streamed, cache) == actual
        assert physical._physical_row_signature(
            cache, streamed
        ) == physical._physical_row_signature(cache, actual)
        assert (
            physical.read_physical_row(
                session, "foreign", parent, cache, dependency_only=True
            )
            is None
        )


@pytest.mark.parametrize("damage", ["ancestor", "checkpoint", "run_id", "branch_id"])
def test_warm_and_cold_tour_reject_changed_bytes(inline, damage):
    path, repo, parent = inline
    url = f"sqlite:///{path}"

    def inspect(repository):
        return CalendarTourService(repository).inspect(run_id="run", branch_id="branch")

    assert inspect(repo) == inspect(repo)
    with sqlite3.connect(path) as db:
        if damage == "ancestor":
            db.execute(
                "UPDATE branch_saved_revisions SET payload_json=replace(payload_json, 'branch', 'brancX') WHERE revision_id=?",
                (parent,),
            )
        else:
            (raw,) = db.execute(
                "SELECT payload_json FROM calendar_player_sporting_checkpoints"
            ).fetchone()
            payload = json.loads(raw)
            if damage == "checkpoint":
                payload["events"] = payload["events"][:-1]
            else:
                payload[damage] = "foreign"
            assert payload != json.loads(raw)
            db.execute(
                "UPDATE calendar_player_sporting_checkpoints SET payload_json=?, fingerprint=?",
                (json.dumps(payload), canonical_hash(payload)),
            )
    for reader in (repo, build_runtime(database_url=url).repository):
        with sqlite3.connect(path) as db:
            before = db.execute("PRAGMA data_version").fetchone()
            with pytest.raises(ValueError):
                inspect(reader)
            assert db.execute("PRAGMA data_version").fetchone() == before


def test_real_warm_walk_streams_the_ancestor(inline, monkeypatch):
    _, repo, parent = inline
    service = CalendarTourService(repo)
    expected = service.inspect(run_id="run", branch_id="branch")
    observed = set()
    original = physical._inline_dependency_row

    def trace(*args):
        row = original(*args)
        if row is not None:
            observed.add(row[:3])
        return row

    monkeypatch.setattr(physical, "_inline_dependency_row", trace)
    assert service.inspect(run_id="run", branch_id="branch") == expected
    assert (parent, "run", "branch") in observed


def test_v2_envelope_in_inline_run_still_goes_to_verified_reader(inline):
    from beta_engine.infrastructure.db.saved_v2_store import SavedV2IntegrityError

    path, repo, parent = inline
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE branch_saved_revisions SET payload_json=? WHERE revision_id=?",
            ('{"saved_v2":{}}', parent),
        )
    with repo._session_factory() as session, physical.native_read_proof_scope():
        session.execute(text("BEGIN"))
        with pytest.raises(SavedV2IntegrityError):
            physical.read_physical_row(
                session,
                "run",
                parent,
                physical._physical_read_cache(session),
                dependency_only=True,
            )


def test_snapshot_invalidation_during_metadata_select_discards_rowid(inline):
    from sqlalchemy import event

    _, repo, parent = inline
    with repo._session_factory() as session, physical.native_read_proof_scope():
        session.execute(text("BEGIN"))
        cache = physical._physical_read_cache(session)
        connection = session.connection()

        @event.listens_for(connection, "before_cursor_execute")
        def invalidate(conn, _cursor, statement, *_):
            if "branch_saved_revisions.rowid" in statement:
                conn.connection.driver_connection.execute(
                    "PRAGMA page_count"
                ).fetchone()

        row = physical.read_physical_row(
            session, "run", parent, cache, dependency_only=True
        )
        assert cache is not physical._physical_read_cache(session)
        assert isinstance(row[9], str)
        assert row[9] == session.get(BranchSavedRevisionModel, parent).payload_json
