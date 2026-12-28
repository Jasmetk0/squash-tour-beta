"""Benchmark boundaries only. No season generation or actual replay."""

import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from tools import bench_fax_endurance as lab


@pytest.mark.parametrize("suffix", [".sqlite", ".meta.json", ".sqlite-wal", ".sqlite-shm", ".sqlite-journal"])
def test_weekly_destination_cannot_alias_storage(tmp_path, suffix):
    with pytest.raises(ValueError, match="alias"):
        lab._check_destinations(tmp_path / "run.sqlite", tmp_path / "out.json", tmp_path / ("run" + suffix))
    assert not list(tmp_path.iterdir())


def test_separate_reports(tmp_path):
    with pytest.raises(ValueError, match="Separate"):
        lab._check_destinations(tmp_path / "run.sqlite", tmp_path / "log", tmp_path / "log")


def test_latest_continuations_avoids_earlier_materialization():
    from beta_engine.domain.tournaments.calendar_global_slots import CalendarNativeSportingWeek, GlobalSlot

    class Checkpoint:
        events = (SimpleNamespace(matches=("a", "b")), CalendarNativeSportingWeek.model_construct(),
                  GlobalSlot.model_construct(accepted=("c", "d")))

        @property
        def competition_root(self):
            raise AssertionError("Should not need the root to read this slot")

    iterator = lab._latest_continuations(Checkpoint())
    assert [next(iterator) for _ in range(4)] == ["d", "c", "b", "a"]


def _weekly(tmp_path, name, ordinals):
    path = tmp_path / name
    rows = (dict(season=i // 61, week=i % 61 + 1, ordinal=i,
                 head_id=str(i), head_root=f"{i:064x}") for i in ordinals)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


@pytest.mark.parametrize("ordinals", [[], [2, 1], [1, 3], [1, 1]])
def test_invalid_coverage(tmp_path, ordinals):
    with pytest.raises(ValueError):
        lab._load_jsonl_by_ordinal([_weekly(tmp_path, "one", ordinals)])


def test_separate_weekly_files_must_share_a_resume_boundary(tmp_path):
    rows = lab._load_jsonl_by_ordinal([_weekly(tmp_path, "a", [60]), _weekly(tmp_path, "b", [61])])
    report = dict(weeks_observed=1,
                  config=dict(target_ordinal=62, initial_ordinal=61, initial_head=["60", f"{60:064x}"]),
                  integrity=dict(final_head_id="61", final_head_root=f"{61:064x}"))
    lab._check_weekly_end(rows, report)
    rows[60]["head_id"] = "other"
    with pytest.raises(ValueError, match="Resume point"):
        lab._check_weekly_end(rows, report)
    with pytest.raises(ValueError, match="reach"):
        lab._check_weekly_end({60: rows[60]}, report)


@pytest.mark.parametrize("field", ["started_at", "head", "steps", "revisions", "anchor"])
def test_replay_checks_complete_unanchored_proof(monkeypatch, field):
    from beta_engine.experiment_gen2 import l5audit

    proof = dict(head="new", started_at="base", anchor="not-used", revisions=1, steps=2)
    chain = [("new", "root", {"steps": ["x", "y"]}), ("base", "old", {"steps": []})]
    with closing(sqlite3.connect(":memory:")) as db:
        store = SimpleNamespace(db=db, assert_same_file=lambda: None,
                                branch_head=lambda *_: ("new", "root"),
                                authenticated_lineage=lambda *_, **kw: chain)
        monkeypatch.setattr(l5audit, "replay_audit", lambda *_, **kw: proof)
        assert lab._verified_replay(store, "r", "b", ("new", "root"))[1] == proof
        proof[field] = None
        with pytest.raises(ValueError, match="Incomplete Replay"):
            lab._verified_replay(store, "r", "b", ("new", "root"))


def test_recovery_identity_excludes_time_but_keeps_both_heads():
    restore = dict(scope="isolated_sqlite_backup", target_revision_id="r1", target_root="a" * 64,
                   restored_head_id="r3", restored_head_root="b" * 64, restore_s=1.5)
    evidence = dict(restore_status="verified", restore_check=restore)
    expected = lab._recovery_identity(evidence)
    restore["restore_s"] = 0.5
    assert lab._recovery_identity(evidence) == expected
    restore["target_revision_id"] = "other"
    assert lab._recovery_identity(evidence) != expected
    with pytest.raises(ValueError, match="Replay"):
        lab._recovery_identity(dict(replay_requested=True, replay_audit_ok=True))
