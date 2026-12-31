"""Children that check closed player weeks while an older position is verified (history_readers.py)."""

import logging
import multiprocessing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import (
    history_readers,
    k27,
    load_readers,
    verified_heads,
)
from tests.experiment_gen2.test_reader_children import career, path  # noqa: F401


@pytest.fixture
def older(career, monkeypatch):  # noqa: F811
    """A real career, an older position, and what each audit has read strictly."""
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "load")
    monkeypatch.setenv(verified_heads.FLAG, "process")
    monkeypatch.setattr(history_readers, "WEEKS", 1)
    monkeypatch.setattr(history_readers, "MIN_WEEKS", 1)
    monkeypatch.setattr(history_readers, "_children", lambda: 1)
    k27._AUDITED.clear()
    closed = {}
    for found in career.ancestors():
        summary = career.store.get_json(career.store.read_header(career.run_id, *found)["summary"])
        closed[found] = summary["k27"]["health"]["closed"] if "k27" in summary else 0
    weeks = max(closed.values()) - 2
    assert weeks > 5
    found = next(found for found, count in closed.items() if count == weeks)
    read, original = [], k27._read_states
    monkeypatch.setattr(k27, "_read_states", lambda *args: read.append(args[2]) or original(*args))
    yield SimpleNamespace(rt=career, found=found, weeks=weeks, read=read)
    k27._AUDITED.clear()
    assert not multiprocessing.active_children()


def verify(older):
    k27._AUDITED.clear()
    older.read.clear()
    older.rt._verify_ancestor(older.found, semantic=True)
    return dict(k27._AUDITED)


def expected(older, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(history_readers, "_started", lambda *_: None)
        return verify(older)


def test_real_children_find_what_this_process_finds(older, monkeypatch, caplog):
    alone, started = expected(older, monkeypatch), history_readers._started

    def finished(rt, found):
        readers = started(rt, found)
        for future in readers.futures.values():
            future.result(120)
        return readers

    monkeypatch.setattr(history_readers, "_started", finished)
    with caplog.at_level(logging.WARNING):
        assert verify(older) == alone
    assert older.read == [older.weeks - 1, older.weeks] and not caplog.records


def test_a_busy_child_is_not_waited_for(older, monkeypatch):
    alone = expected(older, monkeypatch)
    assert verify(older) == alone


@pytest.mark.parametrize("trouble", ["ended", "stuck"])
def test_a_lost_or_stuck_child_costs_only_time(older, monkeypatch, caplog, trouble):
    alone, started = expected(older, monkeypatch), history_readers._started
    monkeypatch.setattr(history_readers, "STALL_SECONDS", 0.1)

    def broken(rt, found):
        readers = started(rt, found)
        future = next(iter(readers.futures.values()))
        if trouble == "ended":
            for child in tuple(readers.pool._processes.values()):
                child.kill()
            with pytest.raises(Exception):
                future.result(60)
        else:  # one that never answers
            readers.futures = {chunk: SimpleNamespace(cancel=lambda: False, done=lambda: False, running=lambda: True)
                               for chunk in readers.futures}
        return readers

    monkeypatch.setattr(history_readers, "_started", broken)
    monkeypatch.setattr(history_readers, "wait", lambda *_, **__: SimpleNamespace(done=()))
    with caplog.at_level(logging.WARNING):
        assert verify(older) == alone
    assert "stopped" in caplog.text


def test_a_failed_start_costs_only_time(older, monkeypatch, caplog):
    alone = expected(older, monkeypatch)
    monkeypatch.setattr(history_readers, "_HistoryReaders", lambda *_: 1 / 0)
    assert verify(older) == alone
    assert "not started" in caplog.text


@pytest.mark.parametrize("name, value", [
    ("SQUASH_GEN2_ARCHIVE_READERS", None), ("SQUASH_GEN2_ARCHIVE_READERS", "1"),
    (verified_heads.FLAG, None), (verified_heads.FLAG, "stored"), (verified_heads.FLAG, "verify"),
])
def test_only_the_profile_starts_them(older, monkeypatch, name, value):
    monkeypatch.setattr(history_readers, "_HistoryReaders", lambda *_: pytest.fail("started"))
    monkeypatch.delenv(name) if value is None else monkeypatch.setenv(name, value)
    assert history_readers._started(older.rt, older.found) is None


def test_no_start_in_a_replay_beside_other_readers_or_for_few_weeks(older, monkeypatch):
    monkeypatch.setattr(history_readers, "_HistoryReaders", lambda *_: "started")
    assert history_readers._started(older.rt, older.found) == "started"
    for owner, name, value in ((older.rt, "_replay", True), (older.rt.store, "read_trace", {}),
                               (older.rt.store, "load_readers", object()),
                               (history_readers, "MIN_WEEKS", older.weeks + 1),
                               (history_readers, "_children", lambda: 0)):
        with monkeypatch.context() as patch:
            patch.setattr(owner, name, value)
            assert history_readers._started(older.rt, older.found) is None
    with monkeypatch.context() as patch:
        patch.setattr(older.rt.store, "db", SimpleNamespace(in_transaction=True))
        assert history_readers._started(older.rt, older.found) is None


def test_children_need_memory(monkeypatch):
    monkeypatch.setattr(history_readers, "other_helpers", lambda: [])
    monkeypatch.setattr(history_readers, "reader_limit", lambda **_: 4)
    room = load_readers.TREE_MIB - load_readers.PARENT_MIB
    reader, child = load_readers.CHILD_MIB, history_readers.CHILD_MIB
    # What is left beside the three, two, one or no readers of past Finals that fit.
    for held, children in ((0, 3), (room - 3 * reader - 2 * child, 2), (room - 3 * reader, 0),
                           (room - 2 * reader - child, 1), (room - child, 1), (room - child + 1, 0),
                           (room + 1, 0), (None, 0)):
        monkeypatch.setattr(history_readers, "held_mib", lambda held=held: held)
        assert history_readers._children() == children
    monkeypatch.setattr(history_readers, "other_helpers", lambda: ["unknown"])
    monkeypatch.setattr(history_readers, "held_mib", lambda: 0)
    assert history_readers._children() == 0
