"""The optional archive encoder must produce the independent official ranking input."""

from contextlib import closing
import hashlib
import sqlite3
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer,
    CalendarRankingResult,
    CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy

pytestmark = pytest.mark.pr_critical
_CLOCK = RunCalendar(8, 4, 2000, 3)


def _week(season, week):
    return CalendarRankingWeek(season_index=season, week=week)


_PLAYERS = tuple(
    CalendarRankingPlayer(player_id=pid, tie_break_token=pid, tour_entry_week=_week(0, 1))
    for pid in ("Z", "Ž", "A")
)


def _results(eid, season=0):
    return tuple(
        CalendarRankingResult(
            edition_id=eid, player_id=p.player_id,
            source_fingerprint=hashlib.sha256((eid + p.player_id).encode()).hexdigest(),
            completed_week=_week(season, 2), first_publication_week=_week(season, 3),
            qualification_points=2, main_points=10 + i, validity_weeks=8,
        )
        for i, p in enumerate(_PLAYERS)
    )


def _expected(results):
    return calculate_calendar_official_ranking(
        run_id="run", branch_id="branch", run_calendar=_CLOCK, week=_week(1, 5),
        policy=OfficialRankingPolicy(policy_id="n", best_n=1), players=_PLAYERS,
        results=results,
    ).input_fingerprint


def _runtime(store):
    from beta_engine.experiment_gen2.l5store import ClosedSeq
    from beta_engine.experiment_gen2.runtime_l5 import _Sink

    return SimpleNamespace(
        store=store, sink=_Sink(store), closed={"tour.results": ClosedSeq("tour.results")},
    )


def _append(target, runtime, batch):
    from beta_engine.experiment_gen2.ledger import u_text

    seq = runtime.closed["tour.results"]
    value = {"calendar": _CLOCK.to_metadata(), "edition_id": batch[0].edition_id,
             "results": [row.model_dump(mode="json") for row in batch]}
    digest = target.put_blob(u_text(value))
    seq.append(target, [digest], [], start=seq.base)
    return digest


def _digest(runtime, live=()):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    return L5Runtime.ranking_input(runtime, {"players": _PLAYERS, "run_calendar": _CLOCK, "results": live})


def test_retains_expired_and_unicode_results_and_interleaves_live_editions(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.l5store import L5Store

    monkeypatch.setenv("G2_RANK_PAGES", "1")
    older, current, other = _results("T-Ž"), _results("T-1", 1), _results("T-2", 1)
    with closing(L5Store(tmp_path / "r.sqlite", create=True)) as store:
        rt = _runtime(store)
        assert _digest(rt) == _expected(())
        key = _append(store, rt, older)
        assert _digest(rt, other) == _expected(older + other)
        first = rt._rank_fragments
        assert _digest(rt, other) == _expected(older + other)
        assert first is rt._rank_fragments
        _append(store, rt, current)
        assert _digest(rt, current + other) == _expected(older + current + other)
        assert rt._rank_fragments.entries[key] is first.entries[key]
        rt.closed["tour.results"] = rt.closed["tour.results"].copy()
        assert _digest(rt, other) == _expected(older + current + other)
        assert rt._rank_fragments.entries[key] is not first.entries[key]


def test_detects_old_blob_change_and_pending_tamper(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    monkeypatch.setenv("G2_RANK_PAGES", "1")
    path = tmp_path / "rank.sqlite"
    with closing(L5Store(path, create=True)) as store:
        rt = _runtime(store)
        older = _results("old")
        key = _append(store, rt, older)
        assert _digest(rt) == _expected(older)
        rt.sink.pending[key] = "forged"
        with pytest.raises(G2IntegrityError, match="pending digest"):
            _digest(rt)
        rt.sink.pending.clear()
        with closing(sqlite3.connect(path)) as writer, writer:
            writer.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"tamper", key))
        with pytest.raises(G2IntegrityError, match="does not inflate"):
            _digest(rt)


def test_draft_bytes_do_not_outlive_their_sink(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    monkeypatch.setenv("G2_RANK_PAGES", "1")
    with closing(L5Store(tmp_path / "rank.sqlite", create=True)) as store:
        rt = _runtime(store)
        older = _results("old")
        _append(rt.sink, rt, older)
        assert _digest(rt) == _expected(older)
        rt.sink.pending.clear()
        with pytest.raises(G2IntegrityError, match="missing"):
            _digest(rt)


def test_duplicate_player_cannot_authorize_an_ambiguous_result(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    monkeypatch.setenv("G2_RANK_PAGES", "1")
    with closing(L5Store(tmp_path / "rank.sqlite", create=True)) as store:
        rt = _runtime(store)
        one = _results("duplicate")[0]
        _append(store, rt, (one, one))
        with pytest.raises(G2IntegrityError, match="Duplicated player"):
            _digest(rt)


def test_batch_uses_one_encoder_call_per_edition(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2 import runtime_l5
    from beta_engine.experiment_gen2.l5store import L5Store

    monkeypatch.setenv("G2_RANK_PAGES", "1")
    old, live = _results('S-]"\\Ž'), _results("live☃", 1)
    batches = []
    encode = runtime_l5._official_bytes

    def counted(value):
        if isinstance(value, list) and value and "edition_id" in value[0]:
            batches.append(len(value))
        return encode(value)

    with closing(L5Store(tmp_path / "rank.sqlite", create=True)) as store:
        rt = _runtime(store)
        _append(store, rt, old)
        monkeypatch.setattr(runtime_l5, "_official_bytes", counted)
        assert _digest(rt, live) == _expected(old + live)
        assert batches == [len(old), len(live)]


def test_same_connection_rewrite_does_not_authorize_an_old_fragment(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    monkeypatch.setenv("G2_RANK_PAGES", "1")
    with closing(L5Store(tmp_path / "rank.sqlite", create=True)) as store:
        rt = _runtime(store)
        old = _results("old")
        key = _append(store, rt, old)
        assert _digest(rt) == _expected(old)
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"tamper", key))
        with pytest.raises(G2IntegrityError, match="does not inflate"):
            _digest(rt)


def test_mid_hash_directory_replacement_cannot_publish(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2 import runtime_l5
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    monkeypatch.setenv("G2_RANK_PAGES", "1")
    with closing(L5Store(tmp_path / "rank.sqlite", create=True)) as store:
        rt = _runtime(store)
        _append(store, rt, _results("old"))
        encode = runtime_l5._official_bytes

        def swapped(value):
            if isinstance(value, list) and value and "tie_break_token" in value[0]:
                rt.closed["tour.results"] = rt.closed["tour.results"].copy()
            return encode(value)

        monkeypatch.setattr(runtime_l5, "_official_bytes", swapped)
        with pytest.raises(G2ConflictError, match="changed"):
            _digest(rt)
        assert not hasattr(rt, "_rank_fragments")
