"""Read-only children validate with the arithmetic of the career, and a dying one never blocks this process."""

import asyncio
import json
import multiprocessing
import os
import sqlite3
import threading
from contextlib import closing, contextmanager
from contextvars import copy_context
from functools import partial

import pytest

from beta_engine.core import sport_arithmetic
from beta_engine.domain.matches import stamina
from beta_engine.domain.players.sport_rng_v3 import world_stream
from beta_engine.experiment_gen2 import (
    active_read,
    archive_workers,
    closed_seasons,
    edition_inspection,
    finals_ahead,
    inspection_workers,
    load_readers,
    match_rng,
    runtime_l5,
    snapshot_scan,
)
from beta_engine.experiment_gen2.l5store import L5Store

MATH = "sport-math.v3.candidate.1"


def _generated(folder, **contract):
    """A short real career with closed matches."""
    from beta_engine.experiment_gen2 import native_creation
    from tools.make_gen2_recovery_depth import generate

    before = dict(os.environ)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(native_creation, "create", partial(native_creation.create, **contract))
        try:
            generate(folder, last=12)  # enough closed events for the children of an Admin read
        finally:
            os.environ.clear()
            os.environ.update(before)
    return folder / "source.sqlite"


@pytest.fixture(scope="module")
def path(tmp_path_factory):
    """A career with its own random numbers and its own arithmetic."""
    return _generated(tmp_path_factory.mktemp("children") / "career", weekly_rng="sport-rng.v3", numerics=MATH)


@pytest.fixture(scope="module")
def ordinary_path(tmp_path_factory):
    """The same career under the default contract, played with the ordinary functions."""
    return _generated(tmp_path_factory.mktemp("children") / "ordinary")


@contextmanager
def _opened(path, monkeypatch):
    for name in ("G2_L5", "G2_INCR", "G2_K27"):
        monkeypatch.setenv(name, "1")
    with closing(sqlite3.connect(path)) as db:
        (header,) = db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()
    header = json.loads(header)
    run, branch = header["run_id"], header["branch_id"]
    with (closing(L5Store(path, run_id=run)) as store,
          closing(runtime_l5.L5Runtime.open(store, run, branch)) as rt):
        yield rt


@pytest.fixture
def career(path, monkeypatch):
    with _opened(path, monkeypatch) as rt:
        yield rt


@pytest.fixture
def ordinary(ordinary_path, monkeypatch):
    with _opened(ordinary_path, monkeypatch) as rt:
        yield rt


def _policy():
    return match_rng.current_stream(), sport_arithmetic._ops.get() is not None


def test_every_child_uses_the_arithmetic_of_the_career(career, monkeypatch):
    source = archive_workers.archive_of(career)
    assert source.stream == world_stream(career.world) and source.stream.numerics == MATH
    assert _policy() == (None, False)
    inside = []

    def look(*_):
        inside.append(_policy())
        return ()

    def in_a_child():
        load_readers._start(source)
        look()
        for scope in reversed(load_readers._scopes):
            scope.__exit__(None, None, None)
        load_readers._store.close()

    monkeypatch.setattr(load_readers, "end_with_parent", lambda: None)
    copy_context().run(in_a_child)
    monkeypatch.setattr(archive_workers, "validated_match_ids", look)
    with pytest.raises(KeyError):  # this stand-in has read nothing
        archive_workers.validated_row(source, "digest")
    assert inside == [(source.stream, True)] * 2


def test_every_reader_hands_the_stream_of_the_career_to_its_children(career, monkeypatch):
    sources = []

    class Stop(Exception):
        pass

    def started(source, *_):
        sources.append(source)
        raise Stop

    class Context:
        Pipe = staticmethod(multiprocessing.Pipe)

        @staticmethod
        def Process(*, args, **_):
            started(*args)

    monkeypatch.setattr(archive_workers, "_readers", lambda *_: 2)
    monkeypatch.setattr(archive_workers, "_Verdicts", started)
    with pytest.raises(Stop):
        archive_workers.absent_events(career, (), None)

    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "load")
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS", "1")
    monkeypatch.setenv("SQUASH_GEN2_FINALS_DIRECT_EVENTS", "0")
    monkeypatch.setattr(archive_workers, "MIN_EVENTS", 0)
    monkeypatch.setattr(load_readers, "_suggested", lambda *_: ({}, {}))
    monkeypatch.setattr(load_readers, "_children", lambda: 1)
    monkeypatch.setattr(load_readers, "_LoadReaders", started)
    with pytest.raises(Stop):
        load_readers._started(career, tuple)

    owner = career.run_id, career.branch_id
    ahead = finals_ahead.FinalsAhead()
    ahead._waiting = {"digest": owner}
    monkeypatch.setattr(finals_ahead.multiprocessing, "get_context", lambda _: Context)
    with pytest.raises(Stop):
        ahead._start(career, owner)

    assert sources == [archive_workers.archive_of(career)] * 3
    assert sources[0].stream is not None


def test_a_real_child_validates_closed_events_like_this_process(career):
    source = archive_workers.archive_of(career)
    digests = list(career.closed["cp.events"].element_digests(career.store))
    with match_rng.active_match_rng(stream=source.stream):
        expected = {digest: archive_workers.validated_match_ids(source, career.store, digest) for digest in digests}
    assert sum(map(len, expected.values())) > 20
    readers = load_readers._LoadReaders(source, dict.fromkeys(digests, "segment"), {"segment": {"no such match"}}, 1)
    try:
        answers = {digest: future.result(120) for digest, future in tuple(readers.futures.items())}
    finally:
        readers.stop()
    assert {digest: answer[0] for digest, answer in answers.items()} == expected


@pytest.fixture
def validated_with(monkeypatch):
    """The stream and arithmetic of every stamina check, the part of a match that recomputes most."""
    seen, power = set(), stamina._power

    def recorded(*args):
        seen.add(_policy())
        return power(*args)

    monkeypatch.setattr(stamina, "_power", recorded)
    return seen


def _source_of_children(rt, ids, events, monkeypatch):
    """What an Admin read gives its children, without starting them."""
    sources = []
    with monkeypatch.context() as patch:
        for name, value in (("_workers", 2), ("_fine_readers", 2), ("reader_limit", 2), ("_tree_room", 2)):
            patch.setattr(inspection_workers, name, lambda *_, value=value, **__: value)
        patch.setattr(inspection_workers, "FEW_MATCHES", 0)  # this small career stands for a large one
        patch.setattr(inspection_workers, "run_segments", lambda source, *_: sources.append(source))
        assert inspection_workers.parallel_rows(rt, ids, events) is None
    (source,) = sources
    return source


@pytest.mark.parametrize("contract", ["career", "ordinary"])
def test_admin_history_uses_the_arithmetic_of_the_career(contract, request, validated_with, monkeypatch):
    rt = request.getfixturevalue(contract)
    stream = world_stream(rt.world)
    assert (stream is not None) is (contract == "career")
    expected = {(stream, stream is not None)}
    editions = edition_inspection._directory(rt, "tour.editions")
    events = edition_inspection._directory(rt, "cp.events")
    ids = edition_inspection._identities(rt, editions)
    source = _source_of_children(rt, ids, events, monkeypatch)
    assert source.stream == stream

    validated_with.clear()  # opening has validated the open part
    with monkeypatch.context() as patch:
        patch.setattr(inspection_workers, "_workers", lambda: 1)
        here = edition_inspection._project_tail(rt, editions, events)
    assert here and validated_with == expected

    validated_with.clear()
    _, rows = inspection_workers._worker(source, (0, events))  # the code of a child
    assert rows == here and validated_with == expected
    assert _policy() == (None, False)
    assert inspection_workers.run_segments(source, [(0, events)], 1) == here  # a real one


def _expected(rt):
    stream = world_stream(rt.world)
    return {(stream, stream is not None)}


@pytest.mark.parametrize("contract", ["career", "ordinary"])
def test_the_cooperative_admin_read_uses_the_arithmetic_of_the_career(contract, request, validated_with, monkeypatch):
    rt = request.getfixturevalue(contract)
    editions = edition_inspection._directory(rt, "tour.editions")
    events = edition_inspection._directory(rt, "cp.events")
    ids = edition_inspection._identities(rt, editions)
    between, sources = set(), []

    async def read():
        session, reader = active_read.ActiveRead(rt), edition_inspection.EditionInspection()
        token = active_read._snapshot(rt, session.version)

        async def watch():  # other requests of this process run between two events
            while True:
                between.add(_policy())
                await asyncio.sleep(0)

        other = asyncio.create_task(watch())
        try:
            await active_read._preload(rt, reader, session.version, token, session)
        finally:
            other.cancel()
        monkeypatch.setattr(inspection_workers, "FEW_MATCHES", 0)
        monkeypatch.setattr(inspection_workers, "_workers", lambda: 2)
        monkeypatch.setattr(inspection_workers, "run_segments", lambda source, *_: sources.append(source))
        monkeypatch.setattr(active_read, "_locate", lambda *_: (0, events))
        assert await active_read._parallel_prefix(rt, ids, events) is None
        (eid, digest), *_ = ids.items()
        row = await active_read._lookup(rt, eid, digest, session.version, token)
        monkeypatch.setattr(active_read, "_group_requested", lambda *_: {(0, events): {
            eid: (index, digest) for index, (eid, digest) in enumerate(ids.items())} | {"another": (99, "digest")}})
        assert await active_read._shared_rows(rt, session.version, token, ()) == {}
        assert row == reader.rows[eid]
        return reader.rows

    monkeypatch.setattr(inspection_workers, "_workers", lambda: 1)
    ordinary_read = edition_inspection._project_tail(rt, editions, events)
    validated_with.clear()
    rows = asyncio.run(read())
    assert rows == ordinary_read
    assert validated_with == _expected(rt) and between == {(None, False)}
    assert [source.stream for source in sources] == [world_stream(rt.world)] * 3


def test_the_check_of_a_week_boundary_uses_the_arithmetic_of_the_career(career, validated_with, monkeypatch):
    """A segment that begins inside a week is decoded once before its reader refuses it."""
    events = edition_inspection._directory(career, "cp.events")
    slot = next(digest for digest in events
                if getattr(edition_inspection._event(career, digest), "accepted", ()))
    ids = edition_inspection._identities(career, edition_inspection._directory(career, "tour.editions"))
    monkeypatch.setattr(inspection_workers, "_keyed_segments", lambda *_: [(1, (slot,), ("match",))])
    monkeypatch.setattr(closed_seasons, "_owners", lambda *_: ids.keys())
    projection = edition_inspection._Projection(career, ids)
    for refused in (lambda: closed_seasons._selected_rows(career, ids, events) == {},
                    lambda: not edition_inspection._scan(projection, (slot,), require_boundary=True),
                    lambda: not asyncio.run(snapshot_scan.scan(projection, (slot,), None, require_boundary=True))):
        validated_with.clear()
        assert refused()
        assert validated_with == _expected(career)


def test_no_source_of_children_can_forget_the_arithmetic():
    with pytest.raises(TypeError, match="stream"):
        inspection_workers._Source("path", "run", "branch", (), {})


def _quick(_=None):
    pass


def _large(size):
    return b"x" * size


def _load_readers():
    readers = load_readers._LoadReaders(None, {}, {}, 1)
    return readers.pool, readers.stop


def _verdicts():
    readers = archive_workers._Verdicts(None, (), 1).__enter__()
    return readers.pool, readers._stop


@pytest.mark.parametrize("start", [_load_readers, _verdicts])
def test_a_child_that_ends_in_the_middle_of_an_answer_never_blocks_the_stop(start, monkeypatch):
    monkeypatch.setattr(load_readers, "_start", _quick)
    for _ in range(3):
        pool, stop = start()
        pool.submit(_large, 1).result(60)
        pool.submit(_large, 2**28)
        writer = pool._result_queue._writer
        assert pool._result_queue._reader.poll(60)  # the answer has begun, and is far too large to be complete
        ending = threading.Thread(target=stop, daemon=True)
        ending.start()
        ending.join(20)
        blocked = ending.is_alive()
        if blocked:  # let this process end after the failure
            writer.close()
            ending.join(20)
        assert not blocked
    assert not multiprocessing.active_children()
