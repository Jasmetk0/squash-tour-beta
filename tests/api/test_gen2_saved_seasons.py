"""Real L5 blobs with a small synthetic Tour manifest and separate draft."""

import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.application.calendar_tour_season_summary import (
    completed_season_indices,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.experiment_gen2 import saved_seasons
from beta_engine.experiment_gen2.edition_inspection import EditionInspection
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import (
    HEADER_L5,
    ClosedSeq,
    L5Store,
    digest_text,
    u_text,
)
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import (
    CLOSING_POLICY,
    FP_DOMAIN,
    L5Runtime,
    acc_fold,
)
from beta_engine.experiment_gen2.saved_seasons import SavedSeasons

pytestmark = pytest.mark.pr_critical
NAME = "tour.transitions"


def _transition(n):
    def at(i):
        return RunWeekPosition(
            calendar=RunCalendar(2, 1, 2030, 4), season_index=i // 2, week=i % 2 + 1
        )

    return CalendarTourTransition(
        command_id=str(n),
        completed_week=at(n),
        target_week=at(n + 1),
        ranking_fingerprint="a" * 64,
        sporting_advance_fingerprint="b" * 64,
        health_fingerprint="c" * 64,
        retired_player_ids=(),
        ages=(),
        public_event={
            "kind": "season_transition_completed"
            if n % 2
            else "week_transition_completed"
        },
    )


@pytest.fixture
def store(tmp_path):
    with closing(L5Store(tmp_path / "saved.db", create=True)) as db:
        yield db


def _head(store, rid, n, *, pointer="branch", damage=None):
    rows = [_transition(i) for i in range(n)]
    hashes = [store.put_blob(u_text(row.model_dump(mode="json"))) for row in rows]
    closed = ClosedSeq(NAME)
    for i, digest in enumerate(hashes[:-1]):
        closed.append(store, [digest], [], start=i)
    if damage in ("foreign", "gap"):
        segment = store.get_json(closed.tail[-1])
        segment.update(
            {"seq": "tour.receipts"} if damage == "foreign" else {"start": 99}
        )
        closed.tail[-1] = store.put_blob(u_text(segment))
    summary = {
        "kind": "g2.l5.summary.v1",
        "closing_policy": CLOSING_POLICY,
        "closed": {NAME: closed.to_json()},
    }
    part = {
        "base": closed.base,
        "closed_root": closed.root,
        "window": hashes[-1:],
        "count": n,
        "closed_acc": acc_fold(GENESIS, hashes[:-1]),
        "acc": acc_fold(GENESIS, hashes),
    }
    if damage in part:
        part[damage] = 77 if damage in ("base", "count") else "0" * 64
    signed = SimpleNamespace(week=rows[-1].target_week, transitions=tuple(rows[-1:]))
    frame = {
        "run_id": "run",
        "branch_id": "branch",
        "week": signed.week.model_dump(mode="json"),
    }
    tour = {"kind": FP_DOMAIN["tour"], "frame": frame, "seqs": {NAME: part}}
    header = {
        "format": HEADER_L5,
        "run_id": "run",
        "revision_id": rid,
        "sequence": n,
        "branch_id": pointer,
        "sporting_branch_id": "branch",
        "components": {TOUR_KEY: store.put_blob(u_text(tour))},
        "summary": store.put_blob(u_text(summary)),
        "tour_fingerprint": digest_text(u_text(L5Runtime._logical(tour))),
    }
    return SimpleNamespace(
        store=store,
        run_id="run",
        pointer_id=pointer,
        branch_id="branch",
        head_id=rid,
        head_root=store.put_revision(header),
        signed=signed,
        closed={NAME: closed},
        state=SimpleNamespace(transitions=rows),
    )


def test_only_saved_boundaries_survive_retention_and_pointer_changes(store):
    reader = SavedSeasons()
    early = _head(store, "early", 1)
    boundary = _head(store, "boundary", 2)
    later = _head(store, "later", 3)
    sibling = _head(store, "fork", 5, pointer="sibling")
    early.closed = later.closed
    early.state = sibling.state
    for rt, expected in (
        (early, ()),
        (boundary, (0,)),
        (later, (0,)),
        (sibling, (0, 1)),
        (early, ()),
    ):
        assert reader.project(rt, completed_season_indices(rt.signed)) == expected
    assert reader.project(sibling, (1, 2)) == (0, 1, 2)


def test_admin_without_closed_editions_still_projects_saved_seasons(store):
    rt = _head(store, "after", 3)
    rt.closed["tour.editions"] = ClosedSeq("tour.editions")
    store.move_branch("run", "branch", rt.head_id, rt.head_root)
    rt._replay = False
    rt._require_adopted = lambda: None
    rt._check_head = lambda: L5Runtime._check_head(rt)
    view = {"saved_completed_seasons": completed_season_indices(rt.signed)}
    assert view["saved_completed_seasons"] == ()
    assert EditionInspection().attach(rt, view)["saved_completed_seasons"] == (0,)


def test_foreign_pointer_and_substituted_window_are_rejected(store):
    rt = _head(store, "saved", 3)
    rt.pointer_id = "sibling"
    with pytest.raises(G2IntegrityError):
        SavedSeasons().project(rt, ())
    rt.pointer_id = "branch"
    rt.signed.transitions = (_transition(1),)
    with pytest.raises(G2IntegrityError):
        SavedSeasons().project(rt, (0,))


@pytest.mark.parametrize(
    "damage", ["foreign", "gap", "count", "base", "closed_root", "closed_acc", "acc"]
)
def test_invalid_saved_prefix_is_rejected_even_with_rehashed_header(store, damage):
    with pytest.raises(G2IntegrityError):
        SavedSeasons().project(_head(store, "broken", 3, damage=damage), ())


def _appended(reader, before, after, *, write=None):
    """One successful append of the Admin, as ``EditionInspection.append_scope`` sees it."""
    inspection = EditionInspection()
    inspection.saved_seasons = reader
    with inspection.append_scope(before):
        head = after()
        before.__dict__.update(head.__dict__)
        if write is not None:
            write()


def test_an_append_reads_only_the_new_transitions(store):
    rt = _head(store, "saved", 5)
    reader = SavedSeasons()
    assert reader.project(rt, ()) == (0, 1)
    fresh = SavedSeasons()
    _appended(reader, rt, lambda: _head(store, "next", 7))
    reads = store.counters.blobs_read
    assert reader.project(rt, ()) == (0, 1, 2)
    carried = store.counters.blobs_read - reads
    assert fresh.project(rt, ()) == (0, 1, 2)
    assert store.counters.blobs_read - reads - carried == carried + 4  # the four known closed rows


def test_an_execute_that_leaves_the_head_alone_rechecks_the_saved_directory(store):
    rt = _head(store, "saved", 5)
    reader = SavedSeasons()
    assert reader.project(rt, ()) == (0, 1)
    digest = rt.closed[NAME].element_digests(store)[0]

    def draft():
        with store.db:
            store.db.execute("CREATE TABLE IF NOT EXISTS draft_rows (x)")
            store.db.execute("INSERT INTO draft_rows VALUES (1)")

    for _ in range(2):
        _appended(reader, rt, lambda: rt, write=draft)
        reads = store.counters.blobs_read
        assert reader.project(rt, ()) == (0, 1)
        assert store.counters.blobs_read > reads  # a successful append does not prove the Saved directory
    with store.db:  # nobody vouches for a write before the append, although the head is the same
        store.db.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (digest,))
    _appended(reader, rt, lambda: rt, write=draft)
    with pytest.raises(G2IntegrityError):
        reader.project(rt, ())


@pytest.mark.parametrize("part", ("closed", "window"))
def test_same_head_execute_does_not_vouch_for_changed_saved_transition(store, part):
    rt = _head(store, "saved", 5)
    reader = SavedSeasons()
    assert reader.project(rt, ()) == (0, 1)
    old_head = (rt.head_id, rt.head_root)
    digest = (
        rt.closed[NAME].element_digests(store)[0]
        if part == "closed"
        else digest_text(u_text(rt.signed.transitions[0].model_dump(mode="json")))
    )

    def draft():
        with store.db:
            store.db.execute("CREATE TABLE IF NOT EXISTS draft_rows (x)")
            store.db.execute("INSERT INTO draft_rows VALUES (1)")
            # Simulate an integrity failure during an otherwise successful local append.
            store.db.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (digest,))

    _appended(reader, rt, lambda: rt, write=draft)
    assert (rt.head_id, rt.head_root) == old_head
    assert reader.holds(rt)
    changes = store.db.total_changes
    for _ in range(2):
        with pytest.raises(G2IntegrityError):
            reader.project(rt, ())
        assert store.db.total_changes == changes


@pytest.mark.parametrize("case", ("before", "failed", "external", "restored"))
def test_only_the_own_successful_append_is_carried(store, case):
    rt = _head(store, "saved", 5)
    reader = SavedSeasons()
    assert reader.project(rt, ()) == (0, 1)
    digest = rt.closed[NAME].element_digests(store)[0]

    def damage(db=store.db):
        with db:
            db.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (digest,))

    if case == "before":  # an unexpected write of this connection is not acknowledged by a later append
        damage()
        _appended(reader, rt, lambda: _head(store, "next", 7))
    elif case == "failed":
        with pytest.raises(RuntimeError):
            _appended(reader, rt, lambda: _head(store, "next", 7),
                      write=lambda: (damage(), (_ for _ in ()).throw(RuntimeError("lost")))[0])
    elif case == "external":
        with closing(sqlite3.connect(store.path)) as other:
            _appended(reader, rt, lambda: _head(store, "next", 7), write=lambda: damage(other))
    else:
        rt.__dict__.update(_head(store, "older", 3).__dict__)  # a Restore is no append
        damage()
    with pytest.raises(G2IntegrityError):
        reader.project(rt, ())


@pytest.mark.parametrize("carried", (False, True))
def test_a_write_during_the_read_ends_the_kept_rows(store, monkeypatch, carried):
    rt = _head(store, "saved", 5)
    reader = SavedSeasons()
    if carried:
        reader.project(rt, ())
        _appended(reader, rt, lambda: _head(store, "next", 7))
    digest = rt.closed[NAME].element_digests(store)[0]
    read = saved_seasons._closed_indices

    def read_then_damage(*args):
        result = read(*args)
        with closing(sqlite3.connect(store.path)) as other, other:
            other.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (digest,))
        return result

    monkeypatch.setattr(saved_seasons, "_closed_indices", read_then_damage)
    reader.project(rt, ())  # ``attach`` rejects this result by its own data_version check
    monkeypatch.setattr(saved_seasons, "_closed_indices", read)
    with pytest.raises(G2IntegrityError):
        reader.project(rt, ())


@pytest.mark.parametrize("field", ("run_id", "branch_id", "calendar"))
def test_the_kept_rows_belong_to_one_career_and_calendar(store, field):
    rt = _head(store, "saved", 5)
    reader = SavedSeasons()
    reader.project(rt, ())
    assert reader.holds(rt)
    other = SimpleNamespace(**rt.__dict__)
    if field == "calendar":
        other.signed = SimpleNamespace(week=SimpleNamespace(calendar="other"))
    else:
        setattr(other, field, "other")
    assert not reader.holds(other)


def test_a_failed_check_after_the_commit_only_drops_the_rows(store, monkeypatch):
    rt = _head(store, "saved", 5)
    reader = SavedSeasons()
    reader.project(rt, ())

    def broken(runtime):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(reader, "_source", broken)
    reader.carry(rt)
    assert reader.source is None


@pytest.mark.parametrize("external", [False, True])
def test_warm_reads_skip_history_until_sqlite_changes(store, external):
    rt = _head(store, "saved", 3)
    reader = SavedSeasons()
    digest = rt.closed[NAME].element_digests(store)[-1]
    assert reader.project(rt, ()) == (0,)
    reads = store.counters.blobs_read
    assert reader.project(rt, ()) == (0,)
    assert store.counters.blobs_read == reads
    with closing(sqlite3.connect(store.path)) as other:
        writer = other if external else store.db
        with writer:
            writer.execute(
                "UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (digest,)
            )
        with pytest.raises(G2IntegrityError):
            reader.project(rt, ())
