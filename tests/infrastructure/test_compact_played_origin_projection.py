"""Compact played-origin reuse is data only, not a stored verification proof."""

import json
import sqlite3
from threading import Lock
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority, CalendarTourEdition,
)
from beta_engine.infrastructure.db import calendar_tour

pytestmark = pytest.mark.pr_critical


def _repository():
    return SimpleNamespace(_revision_validation_lock=Lock())


def _payload():
    calendar = RunCalendar.earth_default(season_count=5)
    edition = CalendarTourEdition(
        schema_version="calendar_tournament_edition.v2",
        edition_id="played-a", name="Historical Open",
        week=RunWeekPosition(calendar=calendar, season_index=0, week=4),
        announcement_week=RunWeekPosition(calendar=calendar, season_index=0, week=3),
        start_slot=1, main_entrant_count=4, ranked=False, point_table={},
        validity_weeks=52,
    )
    authority = CalendarEditionAuthority(
        edition=edition, created_command_id="create", created_saved_head="r0",
    )
    return {
        "run": {"run_calendar": calendar.to_metadata()},
        "content": {
            calendar_tour.COMPONENT_KEY: {"state": {"editions": [
                authority.model_dump(mode="json"),
            ]}},
            "calendar_player_sporting_checkpoint": {"state": {"unrelated": "x" * 10000}},
        },
    }


def _row(connection):
    run, branch, revision, payload = connection.execute(
        "SELECT run, branch, revision, payload FROM origins"
    ).fetchone()
    return SimpleNamespace(run_id=run, branch_id=branch, revision_id=revision, payload_json=payload)


def _borrow(repo):
    proofs = {}
    calendar_tour.borrow_origin_projection_values(repo, proofs)
    return proofs


def test_compact_origin_requires_exact_current_bytes_and_scope(tmp_path, monkeypatch):
    repo = _repository()
    db = sqlite3.connect(tmp_path / "origins.sqlite")
    try:
        db.execute("CREATE TABLE origins (run TEXT, branch TEXT, revision TEXT, payload TEXT)")
        payload = _payload()
        db.execute("INSERT INTO origins VALUES (?, ?, ?, ?)", ("run", "branch", "r1", json.dumps(payload)))
        db.commit()

        calls = []
        original = calendar_tour._origin_inputs

        def counted(row, cache, **kwargs):
            calls.append(row.payload_json)
            return original(row, cache, **kwargs)

        monkeypatch.setattr(calendar_tour, "_origin_inputs", counted)
        p = _borrow(repo)
        clock, first = calendar_tour._played_origin_authority(
            _row(db), p["_global_origin_inputs"], "played-a")
        calendar_tour.retain_origin_projection_values(repo, p)
        assert len(calls) == 1
        assert calendar_tour._PLAYED_ORIGIN_AUTHORITIES not in repo._origin_projection_values
        compact = [k for k in repo._origin_projection_values if calendar_tour._is_compact_played_origin(k)]
        assert len(compact) == 1
        # A caller's mutable nested data must not contaminate a later walk.
        clock["season_count"] = 99
        first.edition.point_table["champion"] = 123
        p = _borrow(repo)
        clock2, second = calendar_tour._played_origin_authority(
            _row(db), p["_global_origin_inputs"], "played-a")
        assert len(calls) == 1  # entire historical projection not decoded again
        assert second is not first and second.edition.point_table == {}
        assert clock2 == payload["run"]["run_calendar"]

        # Even a changed unrelated byte disqualifies reuse of the previous row.
        payload["content"]["calendar_player_sporting_checkpoint"]["state"]["unrelated"] += "!"
        db.execute("UPDATE origins SET payload=?", (json.dumps(payload),))
        db.commit()
        p = _borrow(repo)
        _, third = calendar_tour._played_origin_authority(
            _row(db), p["_global_origin_inputs"], "played-a")
        assert third == second and len(calls) == 2

        # A changed authority under the SAME claimed revision ID must be read.
        payload["content"][calendar_tour.COMPONENT_KEY]["state"]["editions"][0]["edition"]["name"] = "Changed Open"
        db.execute("UPDATE origins SET payload=?", (json.dumps(payload),))
        db.commit()
        p = _borrow(repo)
        _, changed = calendar_tour._played_origin_authority(
            _row(db), p["_global_origin_inputs"], "played-a")
        assert changed.edition.name == "Changed Open" and len(calls) == 3
        calendar_tour.retain_origin_projection_values(repo, p)

        # The same bytes must not cross Run/Branch/Edition scope.
        for statement, value in (
            ("UPDATE origins SET run=?", "other-run"),
            ("UPDATE origins SET branch=?", "other-branch"),
            ("UPDATE origins SET revision=?", "r2"),
        ):
            before = len(calls)
            db.execute(statement, (value,))
            db.commit()
            p = _borrow(repo)
            calendar_tour._played_origin_authority(_row(db), p["_global_origin_inputs"], "played-a")
            assert len(calls) == before + 1
            calendar_tour.retain_origin_projection_values(repo, p)
        p = _borrow(repo)
        before = len(calls)
        _, missing = calendar_tour._played_origin_authority(
            _row(db), p["_global_origin_inputs"], "missing")
        assert missing is None and len(calls) == before + 1
        # New invalid authority still receives the strict decoder on a miss.
        payload["content"][calendar_tour.COMPONENT_KEY]["state"]["editions"][0]["edition"]["main_entrant_count"] = 0
        db.execute("UPDATE origins SET payload=?", (json.dumps(payload),))
        db.commit()
        with pytest.raises(ValueError):
            calendar_tour._played_origin_authority(_row(db), _borrow(repo)["_global_origin_inputs"], "played-a")
    finally:
        db.close()


def test_compact_json_reserves_only_part_of_existing_retention_budget(monkeypatch):
    repo = _repository()
    monkeypatch.setattr(calendar_tour, "_MAX_RETAINED_PLAYED_ORIGIN_BYTES", 8)
    key1 = (calendar_tour._COMPACT_PLAYED_ORIGIN_TAG, "run", "branch", "r1", b"d", "e1")
    key2 = (calendar_tour._COMPACT_PLAYED_ORIGIN_TAG, "run", "branch", "r2", b"d", "e2")
    full = ("run", "branch", "r1", b"d", False)
    proof = {"_global_origin_inputs": {key1: (5, "12345"), full: (32 * 1024 * 1024, "large"), key2: (5, "67890")}}
    calendar_tour.retain_origin_projection_values(repo, proof)
    assert repo._origin_projection_values == {key2: (5, "67890")}
    assert sum(v[0] for v in repo._origin_projection_values.values()) <= 32 * 1024 * 1024
