"""Cold Saved v2 lineage: historical texts read by the verified reader directly.

The cold Tour walk reads every historical Saved v2 text twice (its canonical
proof pass, then its validation after the text was released for bounded memory).
``load_unloaded_saved_v2_text`` runs the same verified reader that the SQL
function runs, on the same connection and snapshot, without copying the
complete text through a SQLite value. Real SQLite throughout; nothing about the
reader is mocked. Observers only count calls or switch the direct read off to
obtain the ordinary ORM result. Tampering edits stored bytes in SQLite directly.
"""

import hashlib
import json
import sqlite3

import pytest
from sqlalchemy import text
from sqlalchemy.orm import defer

from beta_engine.api.deps import build_runtime
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.infrastructure.db import native_fork_runtime_state as runtime_state
from beta_engine.infrastructure.db import saved_v2_store as st
from beta_engine.infrastructure.db.exact_text_digest import (
    row_text_sha256,
    unloaded_column,
)
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_saved_v2_bounded_cold_lineage import lineage

pytestmark = pytest.mark.smoke


def cold(tmp_path, source, name):
    path = tmp_path / name
    copy_database(source, path)
    st.TEXT_DIGESTS.clear()
    return path, build_runtime(database_url=f"sqlite:///{path}").repository


def read(repository):
    return CalendarTourService(repository).inspect(run_id="run", branch_id="branch")


def dump(value):
    return json.dumps(value, sort_keys=True, default=str)


def deferred(session, revision_id):
    return session.get(BranchSavedRevisionModel, revision_id,
                       options=[defer(BranchSavedRevisionModel.payload_json)])


def stored_rows(path):
    with sqlite3.connect(path) as connection:
        return connection.execute(
            "SELECT revision_id, run_id, branch_id, sequence, parent_revision_id, kind, content_hash, "
            "payload_json, change_summary_json FROM branch_saved_revisions ORDER BY sequence").fetchall()


def test_cold_walk_reads_each_historical_v2_text_directly_with_identical_results(
        tmp_path, prepared_slots_v2, monkeypatch):
    rows = lineage(prepared_slots_v2)
    with monkeypatch.context() as patch:
        patch.setattr(runtime_state, "load_unloaded_saved_v2_text", lambda session, model: False)
        ordinary_path, ordinary = cold(tmp_path, prepared_slots_v2, "ordinary.db")
        expected = dump(read(ordinary))
    loaded = []
    original = runtime_state.load_unloaded_saved_v2_text

    def observed(session, model):
        result = original(session, model)
        if result:
            loaded.append(model.revision_id)
        return result

    monkeypatch.setattr(runtime_state, "load_unloaded_saved_v2_text", observed)
    path, repository = cold(tmp_path, prepared_slots_v2, "direct.db")
    assert dump(read(repository)) == expected
    # Every historical text was read directly by the proof pass AND again by
    # its validation (HEAD was loaded with its row and is read only once).
    historical = [row[0] for row in rows[:-1]]
    assert all(loaded.count(revision_id) >= 2 for revision_id in historical), loaded
    assert rows[-1][0] not in loaded
    # A warm read in the same process is unchanged; nothing was written.
    assert dump(read(repository)) == expected
    assert stored_rows(path) == stored_rows(ordinary_path) == stored_rows(prepared_slots_v2)


def test_direct_text_is_the_actual_stored_text_and_binds_like_a_refresh(tmp_path, prepared_slots_v2):
    rows = lineage(prepared_slots_v2)
    _path, repository = cold(tmp_path, prepared_slots_v2, "refresh.db")
    revision_id = rows[-3][0]
    with repository._session_factory() as session, runtime_state.native_read_proof_scope():
        session.execute(text("BEGIN"))
        ordinary = session.get(BranchSavedRevisionModel, revision_id).payload_json
        session.expunge_all()
        model = runtime_state.retain_saved_model(session, deferred(session, revision_id))
        assert unloaded_column(model, "payload_json")
        assert runtime_state.load_unloaded_saved_v2_text(session, model) is True
        assert model.payload_json == ordinary
        assert not session.dirty and not runtime_state.sqlalchemy_inspect(model).modified
        cache = runtime_state._physical_read_cache(session)
        assert cache["refreshed_texts"][("run", revision_id)] is model.payload_json
        # Already loaded: never read again.
        assert runtime_state.load_unloaded_saved_v2_text(session, model) is False
        # Release binds the text's digest to its actual envelope (as in the
        # cold proof pass); the released text is then read again directly.
        assert runtime_state.release_snapshot_saved_text(session, "run", revision_id) > 0
        assert unloaded_column(model, "payload_json")
        assert runtime_state.load_unloaded_saved_v2_text(session, model) is True
        assert model.payload_json == ordinary
        # Recorded exactly like an ORM refresh: its digest binds through the
        # actual envelope and re-hashed nodes, and equals the text's own hash.
        assert runtime_state.bind_refreshed_text_digest(session, model) is True
        assert row_text_sha256(model, "payload_json") == hashlib.sha256(ordinary.encode("utf-8")).digest()


def test_direct_text_declines_and_leaves_the_ordinary_read(tmp_path, prepared_slots_v2, prepared_slots):
    rows = lineage(prepared_slots_v2)
    revision_id = rows[-2][0]
    path, repository = cold(tmp_path, prepared_slots_v2, "decline.db")
    # Outside a native read scope.
    with repository._session_factory() as session:
        session.execute(text("BEGIN"))
        assert runtime_state.load_unloaded_saved_v2_text(session, deferred(session, revision_id)) is False
    with repository._session_factory() as session, runtime_state.native_read_proof_scope():
        session.execute(text("BEGIN"))
        # A pending writer: never read through its unit of work.
        model = deferred(session, revision_id)
        other = session.get(BranchSavedRevisionModel, rows[-3][0])
        other.kind = "pending-change"
        assert session.dirty
        assert runtime_state.load_unloaded_saved_v2_text(session, model) is False
        session.rollback()
    # A v1 Run keeps the ORM read of its inline text.
    v1_path, v1_repository = cold(tmp_path, prepared_slots, "v1.db")
    with sqlite3.connect(v1_path) as connection:
        v1_revision = connection.execute(
            "SELECT revision_id FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0]
    with v1_repository._session_factory() as session, runtime_state.native_read_proof_scope():
        session.execute(text("BEGIN"))
        model = deferred(session, v1_revision)
        assert runtime_state.load_unloaded_saved_v2_text(session, model) is False
        assert unloaded_column(model, "payload_json")
        assert json.loads(model.payload_json)["run"]["run_id"] == "run"
    # An inline (downgraded) row inside a v2 Run is not an envelope: declined,
    # and the ordinary verified read rejects it exactly as before.
    with repository._session_factory() as session:
        logical = session.get(BranchSavedRevisionModel, revision_id).payload_json
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE branch_saved_revisions SET payload_json=? WHERE revision_id=?",
                           (logical, revision_id))
    with repository._session_factory() as session, runtime_state.native_read_proof_scope():
        session.execute(text("BEGIN"))
        model = deferred(session, revision_id)
        assert runtime_state.load_unloaded_saved_v2_text(session, model) is False
        with pytest.raises(st.SavedV2IntegrityError, match="inline"):
            _ = model.payload_json


def test_direct_text_fails_closed_on_changed_nodes_and_follows_savepoint_rollback(tmp_path, prepared_slots_v2):
    rows = lineage(prepared_slots_v2)
    revision_id, _chars, root = rows[-3]
    path, repository = cold(tmp_path, prepared_slots_v2, "tamper.db")
    with repository._session_factory() as session:
        expected = session.get(BranchSavedRevisionModel, revision_id).payload_json
    with repository._session_factory() as session, runtime_state.native_read_proof_scope():
        session.execute(text("BEGIN"))
        model = runtime_state.retain_saved_model(session, deferred(session, revision_id))
        # Warm this snapshot's verified node cache with the actual bytes first.
        assert runtime_state.load_unloaded_saved_v2_text(session, model) is True
        assert model.payload_json == expected
        assert runtime_state.release_snapshot_saved_text(session, "run", revision_id) > 0
        # Direct SQL on the same driver connection, inside a savepoint.
        driver = session.connection().connection.driver_connection
        driver.execute("SAVEPOINT tamper")
        driver.execute("DROP TRIGGER IF EXISTS saved_revision_nodes_no_update")
        assert driver.execute("UPDATE saved_revision_nodes SET body = body || ' ' WHERE run_id='run' AND digest=?",
                              (root,)).rowcount == 1
        with pytest.raises(st.SavedV2IntegrityError):
            runtime_state.load_unloaded_saved_v2_text(session, model)
        assert unloaded_column(model, "payload_json")
        # The rollback restores the actual bytes; the reader authenticates them
        # again (nothing from the failed read was retained).
        driver.execute("ROLLBACK TO tamper")
        driver.execute("RELEASE tamper")
        assert runtime_state.load_unloaded_saved_v2_text(session, model) is True
        assert model.payload_json == expected
        session.rollback()
    # Committed tampering: a fresh cold read rejects it, as does the reader.
    with sqlite3.connect(path) as connection:
        connection.execute("DROP TRIGGER IF EXISTS saved_revision_nodes_no_update")
        connection.execute("UPDATE saved_revision_nodes SET body = body || ' ' WHERE run_id='run' AND digest=?",
                           (root,))
    st.TEXT_DIGESTS.clear()
    tampered = build_runtime(database_url=f"sqlite:///{path}").repository
    with pytest.raises((ValueError, KeyError, TypeError)):
        read(tampered)
    with tampered._session_factory() as session, runtime_state.native_read_proof_scope():
        session.execute(text("BEGIN"))
        with pytest.raises(st.SavedV2IntegrityError):
            runtime_state.load_unloaded_saved_v2_text(session, deferred(session, revision_id))


def test_cold_v2_read_after_horizon_extension_is_unchanged_and_rejects_damage(
        tmp_path, prepared_slots_v2, monkeypatch):
    from tests.api.test_calendar_sporting_horizon_extension import extend, extension
    from tests.api.test_calendar_tour_flow import tour_url
    from tests.api.test_saved_revision_history_api import ApiServer, _request

    extended = tmp_path / "extended-v2.db"
    copy_database(prepared_slots_v2, extended)
    st.TEXT_DIGESTS.clear()
    with ApiServer(database_url=f"sqlite:///{extended}") as server:
        assert _request("GET", tour_url(server))[0] == 200
        status, review = extension(server, 4)
        assert status == 200 and review["can_save"], review
        status, receipt = extend(server, review, "direct-text-extension")
        assert status == 200, receipt
        served = _request("GET", tour_url(server))
        assert served[0] == 200
    with monkeypatch.context() as patch:
        patch.setattr(runtime_state, "load_unloaded_saved_v2_text", lambda session, model: False)
        _path, ordinary = cold(tmp_path, extended, "extended-ordinary.db")
        expected = dump(read(ordinary))
    path, repository = cold(tmp_path, extended, "extended-direct.db")
    assert dump(read(repository)) == expected
    # The same HTTP view from a fresh runtime (new app, cleared text digests).
    st.TEXT_DIGESTS.clear()
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        assert _request("GET", tour_url(server)) == served
    # A damaged pre-extension ancestor still fails closed cold.
    rows = lineage(extended)
    damaged = tmp_path / "extended-damaged.db"
    copy_database(extended, damaged)
    with sqlite3.connect(damaged) as connection:
        connection.execute("DROP TRIGGER IF EXISTS saved_revision_nodes_no_update")
        assert connection.execute(
            "UPDATE saved_revision_nodes SET body = body || ' ' WHERE run_id='run' AND digest=?",
            (rows[len(rows) // 2][2],)).rowcount == 1
    st.TEXT_DIGESTS.clear()
    with pytest.raises((ValueError, KeyError, TypeError)):
        read(build_runtime(database_url=f"sqlite:///{damaged}").repository)
