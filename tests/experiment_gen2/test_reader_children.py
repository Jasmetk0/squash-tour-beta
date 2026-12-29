"""Read-only children validate with the arithmetic of the career, and a dying one never blocks this process."""

import json
import multiprocessing
import os
import sqlite3
import threading
from contextlib import closing
from contextvars import copy_context
from functools import partial

import pytest

from beta_engine.core import sport_arithmetic
from beta_engine.domain.players.sport_rng_v3 import world_stream
from beta_engine.experiment_gen2 import (
    archive_workers,
    finals_ahead,
    load_readers,
    match_rng,
    runtime_l5,
)
from beta_engine.experiment_gen2.l5store import L5Store

MATH = "sport-math.v3.candidate.1"


@pytest.fixture(scope="module")
def path(tmp_path_factory):
    """A short real career with closed matches, its own random numbers and its own arithmetic."""
    from beta_engine.experiment_gen2 import native_creation
    from tools.make_gen2_recovery_depth import generate

    folder = tmp_path_factory.mktemp("children") / "career"
    before = dict(os.environ)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(native_creation, "create", partial(
            native_creation.create, weekly_rng="sport-rng.v3", numerics=MATH))
        try:
            generate(folder, last=9)
        finally:
            os.environ.clear()
            os.environ.update(before)
    return folder / "source.sqlite"


@pytest.fixture
def career(path, monkeypatch):
    for name in ("G2_L5", "G2_INCR", "G2_K27"):
        monkeypatch.setenv(name, "1")
    with closing(sqlite3.connect(path)) as db:
        (header,) = db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()
    header = json.loads(header)
    run, branch = header["run_id"], header["branch_id"]
    with (closing(L5Store(path, run_id=run)) as store,
          closing(runtime_l5.L5Runtime.open(store, run, branch)) as rt):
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
        assert pool._result_queue._reader.poll(60)  # the answer has begun, and is far too large to be complete
        ending = threading.Thread(target=stop, daemon=True)
        ending.start()
        ending.join(20)
        assert not ending.is_alive()
    assert not multiprocessing.active_children()
