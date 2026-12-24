"""Authenticated batch lookup of exact archived Official Ranking publications."""

from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
    CalendarRankingWeek,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.experiment_gen2 import archive_facts, history_lookup
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def archive(tmp_path):
    with closing(L5Store(tmp_path / "rankings.db", create=True)) as store:
        rt = object.__new__(L5Runtime)
        rt.store, rt.counters, rt.sink = store, store.counters, _Sink(store)
        rt.run_id, rt.branch_id = "run", "branch"
        rt.clock = RunCalendar.fax_default()
        seq = ClosedSeq("tour.rankings")
        rt.closed = {seq.name: seq}

        def snapshot(week, *, branch="branch", token="a"):
            return CalendarOfficialRankingSnapshot(
                run_id="run", branch_id=branch, run_calendar=rt.clock.to_metadata(),
                week=CalendarRankingWeek(season_index=0, week=week),
                policy=OfficialRankingPolicy(policy_id="batch-archive", best_n=15),
                input_fingerprint=token * 64, rows=(),
            )

        def close(*snapshots):
            for value in snapshots:
                digest = rt.sink.put_blob(value.model_dump_json())
                seq.append(rt.sink, [digest], [], start=seq.base)
            rt.sink.flush()

        yield rt, snapshot, close


def test_batch_reads_closed_records_once_and_prefers_current_window(archive, monkeypatch):
    monkeypatch.delenv("SQUASH_GEN2_ARCHIVE_FACTS", raising=False)
    rt, snapshot, close = archive
    def ordinal(week):
        return rt.clock.ordinal(0, week)

    one, two, three, four = (snapshot(week) for week in range(1, 5))
    live = snapshot(1, token="b")
    close(one, two, three, four)
    rt.state = SimpleNamespace(rankings=(live,))
    reads = []
    original = history_lookup.read

    def counted(sink, digest):
        reads.append(digest)
        return original(sink, digest)

    monkeypatch.setattr(history_lookup, "read", counted)
    requested = [ordinal(3), ordinal(1), ordinal(2), ordinal(3)]
    result = rt.rankings_at(iter(requested))
    assert result == {ordinal(1): live, ordinal(2): two, ordinal(3): three}
    assert len(reads) == len(set(reads)) == 3  # scanned prefix, not W4
    reads.clear()
    assert rt.rankings_at(()) == {}
    assert rt.ranking_at(ordinal(1)) == live
    assert not reads
    assert rt.rankings_at((ordinal(3), ordinal(5))) == {ordinal(3): three}
    assert len(reads) == 4


def test_batch_rejects_foreign_archived_ranking_even_between_targets(archive):
    rt, snapshot, close = archive
    rt.state = SimpleNamespace(rankings=())
    close(snapshot(1), snapshot(2, branch="other"), snapshot(3))
    first, last = rt.clock.ordinal(0, 1), rt.clock.ordinal(0, 3)
    assert rt.ranking_at(first) == snapshot(1)
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        rt.rankings_at((first, last))
    # What the caller keeps of a snapshot changes neither the scan nor its checks.
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        rt.rankings_at((first, last), identity_only=True)


def test_batch_can_keep_a_part_of_closed_and_current_snapshots(archive):
    rt, snapshot, close = archive
    closed, live = snapshot(1), snapshot(2)
    close(closed)
    rt.state = SimpleNamespace(rankings=(live,))
    first, second = rt.clock.ordinal(0, 1), rt.clock.ordinal(0, 2)
    kept = rt.rankings_at((first, second), identity_only=True)
    assert {ordinal: vars(part) for ordinal, part in kept.items()} == {
        first: {"week": closed.week, "fingerprint": closed.fingerprint},
        second: {"week": live.week, "fingerprint": live.fingerprint}}


@pytest.fixture
def known(archive, monkeypatch):
    """Three closed publications this open store has already validated once."""
    monkeypatch.setenv(archive_facts.FLAG, "1")
    rt, snapshot, close = archive
    rt.state = SimpleNamespace(rankings=())
    published = {rt.clock.ordinal(0, week): snapshot(week) for week in (1, 2, 3)}
    close(*published.values())
    assert rt.rankings_at(published) == published
    monkeypatch.setattr(history_lookup, "read", lambda *_: pytest.fail("A known publication was decoded again"))
    yield rt, published

def _digests(rt):
    return tuple(rt.closed["tour.rankings"].element_digests(rt.sink))


def test_known_rankings_are_not_decoded_again_but_every_row_is_proven(known):
    rt, published = known
    rt.store.read_trace = {}
    kept = rt.rankings_at(published, identity_only=True)
    assert {ordinal: vars(part) for ordinal, part in kept.items()} == {
        ordinal: {"week": value.week, "fingerprint": value.fingerprint} for ordinal, value in published.items()}
    # A proof of the verified head (verified_heads.py) covers exactly what was read.
    assert set(_digests(rt)) <= rt.store.read_trace.keys()


@pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?",
                                    "DELETE FROM l5_blobs WHERE digest=?"])
def test_a_known_ranking_whose_row_is_damaged_still_fails(known, damage):
    rt, published = known
    rt.store.db.execute(damage, (_digests(rt)[1],))
    with pytest.raises(G2IntegrityError):
        rt.rankings_at(published, identity_only=True)


def test_a_requested_ranking_is_always_decoded_and_facts_belong_to_one_owner(known, monkeypatch):
    rt, published = known
    monkeypatch.undo()
    monkeypatch.setenv(archive_facts.FLAG, "1")
    last = max(published)
    assert rt.rankings_at((last,)) == {last: published[last]}
    rt.branch_id = "other"
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        rt.rankings_at((last,), identity_only=True)
