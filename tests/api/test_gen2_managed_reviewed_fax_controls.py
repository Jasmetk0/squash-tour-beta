"""Small position read retains the standard file, journal and snapshot guards."""

import sqlite3
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.api.gen2_managed_admin import (
    _tour_position_token,
    reviewed_fax_controls,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError

_HEAD, _ROOT, _LINK = "saved-w3", "a" * 64, "b" * 64


def _runtime(db):
    return SimpleNamespace(
        run_id="run", pointer_id="branch", head_id=_HEAD, head_root=_ROOT,
        cp_fp="c" * 64, tour_fingerprint="d" * 64, draft_version=0,
        pending=[], draft_link="0" * 64,
        state=SimpleNamespace(week=SimpleNamespace(season_index=0, week=3), slot_cursor=2),
        store=SimpleNamespace(db=db, read_header=Mock()), _check_head=Mock(),
    )


def _schema(db):
    db.execute("CREATE TABLE l5_drafts(branch_id TEXT, seq INT, base_root TEXT, link TEXT)")
    db.execute("CREATE TABLE test_meta(data TEXT)")
    db.commit()


def test_bounded_controls_matches_standard_position_without_full_projection(tmp_path):
    with closing(sqlite3.connect(tmp_path / "ledger.sqlite")) as db:
        _schema(db)
        runtime = _runtime(db)
        version = db.execute("PRAGMA data_version").fetchone()[0]
        view, token = reviewed_fax_controls(runtime, version)
        assert view == {
            "schema_version": "gen2_managed_reviewed_fax_controls.v1",
            "run_id": "run", "branch_id": "branch", "saved_head_revision_id": _HEAD,
            "checkpoint_fingerprint": runtime.cp_fp, "tour_fingerprint": runtime.tour_fingerprint,
            "draft_version": 0, "pending_draft_entries": 0, "saved": True,
            "season_index": 0, "week": 3, "slot_cursor": 2,
        }
        assert token == _tour_position_token(runtime)
        runtime.store.read_header.assert_called_once_with("run", _HEAD, _ROOT)
        assert runtime._check_head.call_count == 2

        db.execute("INSERT INTO l5_drafts VALUES ('branch', 1, ?, ?)", (_ROOT, _LINK))
        db.commit()
        with pytest.raises(G2ConflictError, match="Draft journal changed"):
            reviewed_fax_controls(runtime, version)
        runtime.pending, runtime.draft_version, runtime.draft_link = [{}], 1, _LINK
        draft, position = reviewed_fax_controls(runtime, version)
        assert position == _tour_position_token(runtime) and position != token
        assert draft["draft_version"] == 1 and not draft["saved"] and draft["pending_draft_entries"] == 1


def test_external_change_with_same_head_and_tail_cannot_reuse_position(tmp_path):
    path = tmp_path / "ledger.sqlite"
    with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(path)) as external:
        _schema(db)
        runtime = _runtime(db)
        version = db.execute("PRAGMA data_version").fetchone()[0]
        external.execute("INSERT INTO test_meta VALUES ('unrelated')")
        external.commit()
        with pytest.raises(G2ConflictError, match="external write"):
            reviewed_fax_controls(runtime, version)
        runtime.store.read_header.assert_not_called()


def test_external_write_during_controls_read_is_refused(tmp_path):
    path = tmp_path / "ledger.sqlite"
    with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(path)) as external:
        _schema(db)
        runtime = _runtime(db)
        version = db.execute("PRAGMA data_version").fetchone()[0]

        def write(*_):
            external.execute("INSERT INTO test_meta VALUES ('changed during header read')")
            external.commit()

        runtime.store.read_header.side_effect = write
        with pytest.raises(G2ConflictError, match="changed during controls"):
            reviewed_fax_controls(runtime, version)
