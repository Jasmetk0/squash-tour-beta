"""Advance validation may only spare admission the events a child already proved irrelevant."""
import multiprocessing
import os
import queue
import signal
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import (
    archive_facts,
    archive_workers,
    finals_ahead,
    inspection_budget,
    history_lookup,
    runtime_l5,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.stuck_helpers import new_processes_never_start
from tests.experiment_gen2.test_grouped_finals_match_history import (  # noqa: F401
    archive,
    select_model,
)

SPAWN = multiprocessing.get_context


class Child:
    """The child in this process: it works as soon as it starts, or up to ``Child.limit`` events."""

    made, limit = [], None

    def __init__(self, *, target, args, daemon):
        assert daemon and target is finals_ahead._validate
        (self.source, self.pipe), self.running = args, False
        Child.made.append(self)

    def start(self):
        self.digests = self.pipe.recv()
        self.pipe.recv = lambda: self.digests[:self.limit]
        finals_ahead._validate(self.source, self.pipe)
        self.running = self.limit is not None
        self.pipe.other.ended = not self.running

    def terminate(self):
        self.running = False

    kill = terminate

    def join(self, timeout):
        assert timeout and not self.running

    def is_alive(self):
        return self.running


class Pipe:
    """One end of a pipe within this process."""

    def __init__(self):
        self.received, self.other, self.ended = queue.Queue(), self, False

    def send(self, message):
        self.other.received.put(message)

    def poll(self):
        return not self.received.empty() or self.ended

    def recv(self):
        if self.ended and self.received.empty():
            raise EOFError
        return self.received.get(timeout=10)

    def close(self):
        pass


def _context(name):
    assert name == "spawn"
    ours, theirs = Pipe(), Pipe()
    ours.other, theirs.other = theirs, ours
    return SimpleNamespace(Process=Child, Pipe=lambda: (ours, theirs))


@pytest.fixture
def career(archive, monkeypatch):  # noqa: F811
    """A season with two direct-entry Editions, D1 and D2, and one ordinary Edition."""
    rt, append = archive
    monkeypatch.setenv(finals_ahead.FLAG, "1")
    monkeypatch.setenv(archive_facts.FLAG, "1")
    monkeypatch.setattr(runtime_l5, "_event_model", select_model)
    monkeypatch.setattr(finals_ahead, "_room", lambda: True)
    monkeypatch.setattr(finals_ahead.multiprocessing, "get_context", _context)
    monkeypatch.setattr(Child, "limit", None)
    monkeypatch.setattr(Child, "made", [])
    rt.signed = SimpleNamespace(week=SimpleNamespace(season_index=1, ordinal=70))
    spec = SimpleNamespace(cutoff_week=SimpleNamespace(season_index=1, ordinal=116),
                           direct_entry_event_ids=("D1", "D2"))
    other = SimpleNamespace(cutoff_week=SimpleNamespace(season_index=2, ordinal=177),
                            direct_entry_event_ids=("NEXT",))
    rt.native_qmain = SimpleNamespace(all_finals=(spec, other))
    decoded, original = [], history_lookup._accepted

    def accepted(owner, text, model):
        matches = original(owner, text, model)
        if owner is rt:
            decoded.extend(match.match_id for match in matches)
        return matches

    monkeypatch.setattr(history_lookup, "_accepted", accepted)
    return rt, append, decoded


def _segment(rt, append, edition, count=5):
    ids = [f"{edition}:m{n}" for n in range(count)]
    digests = append([(mid, "branch") for mid in ids])
    rt.store.index_put([("match", mid, rt.closed["cp.events"].tail[-1], n) for n, mid in enumerate(ids)])
    return digests


def _ids(rt, *ids):
    return [match.match_id for match in history_lookup.grouped_matches(rt, ids, runtime_l5._event_model)]


def test_admission_decodes_only_the_finals_and_still_reads_every_row(career):
    rt, append, decoded = career
    for edition in ("D1", "D10", "X", "NEXT", "D2"):
        _segment(rt, append, edition)
    finals_ahead.after_save(rt)
    finals_ahead.after_save(rt)
    ahead, = Child.made
    assert len(ahead.digests) == 10  # D1 and D2, not D10
    counters = rt.counters
    reads = counters.blobs_read + counters.blob_exact_reuses
    assert _ids(rt, "D2:m4", "D1:m4") == ["D2:m4", "D1:m4"]
    assert sorted(decoded) == ["D1:m4", "D2:m4"]
    assert counters.blobs_read + counters.blob_exact_reuses - reads >= 10
    assert not rt.store.finals_ahead._answers and rt.store.finals_ahead._child is None


def test_later_segments_wait_until_the_only_child_has_ended(career, monkeypatch):
    rt, append, decoded = career
    monkeypatch.setattr(Child, "limit", 2)
    _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    _segment(rt, append, "D2")
    finals_ahead.after_save(rt)
    ahead = rt.store.finals_ahead
    assert len(Child.made) == 1 and [len(ahead._answers), len(ahead._asked), len(ahead._waiting)] == [2, 3, 5]
    # An unrelated history lookup neither stops the child nor takes its answers.
    _segment(rt, append, "X")
    assert _ids(rt, "X:m0") == ["X:m0"]
    assert Child.made[0].running and len(ahead._answers) == 2
    decoded.clear()
    assert _ids(rt, "D1:m4", "D2:m4") == ["D1:m4", "D2:m4"]
    assert len(decoded) == 8 and not Child.made[0].running
    assert not (ahead._answers or ahead._asked or ahead._waiting)


def test_work_for_other_finals_goes_on_after_a_lookup_took_its_own(career, monkeypatch):
    rt, append, decoded = career
    monkeypatch.setattr(Child, "limit", 1)
    _segment(rt, append, "D1")
    others = _segment(rt, append, "D2")
    finals_ahead.after_save(rt)
    ahead = rt.store.finals_ahead
    assert _ids(rt, "D1:m4") == ["D1:m4"] and len(decoded) == 4
    assert not Child.made[0].running and list(ahead._waiting) == others
    monkeypatch.setattr(Child, "limit", None)
    finals_ahead.after_save(rt)
    assert Child.made[1].digests == others
    assert _ids(rt, "D2:m4") == ["D2:m4"] and decoded[4:] == ["D2:m4"]


def test_no_work_is_left_over_once_the_finals_are_due(career, monkeypatch):
    rt, append, _ = career
    monkeypatch.setattr(Child, "limit", 1)
    _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    finals_ahead.give_way(rt.store)
    assert rt.store.finals_ahead._waiting
    rt.signed.week.ordinal = 116
    finals_ahead.after_save(rt)
    assert len(Child.made) == 1 and not rt.store.finals_ahead._waiting


def test_another_history_of_the_same_length_is_noticed(career):
    rt, append, _ = career
    seq = rt.closed["cp.events"]
    old = seq.copy()
    _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    rt.closed["cp.events"] = seq = old  # Restore, then other matches
    digests = [rt.store.put_blob(f'{{"schema_version": "fixture", "records": [["D1:m{n}", "branch"]] }}')
               for n in range(5)]
    segment = seq.append(rt.store, digests, [f"match:D1:m{n}" for n in range(5)], start=seq.base)
    rt.store.index_put([("match", f"D1:m{n}", segment, n) for n in range(5)])
    finals_ahead.after_save(rt)
    assert [len(child.digests) for child in Child.made] == [5, 5] and Child.made[1].digests == digests


@pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?",
                                    "DELETE FROM l5_blobs WHERE digest=?"])
@pytest.mark.parametrize("before", [True, False])
def test_a_damaged_row_fails_admission_whenever_it_was_damaged(career, damage, before):
    rt, append, _ = career
    digests = _segment(rt, append, "D1")
    if before:
        rt.store.db.execute(damage, (digests[2],))
    finals_ahead.after_save(rt)
    if not before:
        rt.store.db.execute(damage, (digests[2],))
    with pytest.raises(G2IntegrityError):
        _ids(rt, "D1:m4")


def test_an_invalid_or_foreign_event_gives_no_answer_and_fails_admission(career, monkeypatch):
    rt, append, _ = career
    append([("D1:m0", "branch"), ("D1:m1", "foreign"), ("D1:m2", "branch")])
    rt.store.index_put([("match", "D1:m0", rt.closed["cp.events"].tail[-1], 0)])
    judged = []

    def match_ids(source, digest, original=archive_workers.validated_row):
        judged.append(original(source, digest))
        return judged[-1]

    monkeypatch.setattr(archive_workers, "validated_row", match_ids)

    def model(doc):
        def decode(raw):
            event = select_model(doc).model_validate_json(raw)
            event.branch_id = event.accepted[0].branch_id
            return event
        return SimpleNamespace(model_validate_json=decode)

    monkeypatch.setattr(runtime_l5, "_event_model", model)
    finals_ahead.after_save(rt)
    assert [row and row[0] for row in judged] == [("D1:m0",), None, ("D1:m2",)]
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        _ids(rt, "D1:m2")


def test_a_lost_child_leaves_the_rest_to_admission(career, monkeypatch, caplog):
    rt, append, decoded = career
    monkeypatch.setattr(Child, "limit", 2)
    _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    rt.store.finals_ahead._reader.ended = True
    assert _ids(rt, "D1:m4") == ["D1:m4"] and decoded == ["D1:m2", "D1:m3", "D1:m4"]
    assert "ended early" in caplog.text


def test_verify_validates_everything_and_rejects_another_answer(career, monkeypatch):
    rt, append, decoded = career
    monkeypatch.setenv(archive_facts.FLAG, "verify")
    _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    assert _ids(rt, "D1:m4") == ["D1:m4"] and len(decoded) == 5
    monkeypatch.setattr(archive_workers, "validated_row", lambda *_: (("wrong",), b""))
    _segment(rt, append, "D2")
    finals_ahead.after_save(rt)
    with pytest.raises(G2IntegrityError, match="another answer"):
        _ids(rt, "D2:m4")


@pytest.mark.parametrize("change", ["flag", "facts", "replay", "cutoff", "other"])
def test_nothing_starts_without_its_conditions(career, monkeypatch, change):
    rt, append, _ = career
    _segment(rt, append, "D1")
    if change in ("flag", "facts"):
        monkeypatch.delenv(finals_ahead.FLAG if change == "flag" else archive_facts.FLAG)
    elif change == "replay":
        rt._replay = True
    elif change == "cutoff":
        rt.signed.week.ordinal = 116
    else:
        rt.native_qmain = SimpleNamespace()  # an Edition without a portfolio
    finals_ahead.after_save(rt)
    assert not Child.made


def test_short_memory_postpones_the_work_and_a_problem_never_fails_a_save(career, monkeypatch, caplog):
    rt, append, _ = career
    _segment(rt, append, "D1")
    monkeypatch.setattr(finals_ahead, "_room", lambda: False)
    finals_ahead.after_save(rt)
    assert not Child.made
    monkeypatch.setattr(finals_ahead, "_room", lambda: True)
    finals_ahead.after_save(rt)
    finals_ahead.after_save(rt)
    assert len(rt.store.finals_ahead._answers) == 5
    _segment(rt, append, "D2")
    with monkeypatch.context() as patch:
        patch.setattr(Child, "start", lambda _: 1 / 0)
        finals_ahead.after_save(rt)
    assert "not started: ZeroDivisionError" in caplog.text
    finals_ahead.after_save(rt)  # the work was not lost
    finals_ahead.after_save(rt)
    assert len(rt.store.finals_ahead._answers) == 10


def _named(source, digest):
    """A picklable stand-in for the strict validation of a real child."""
    return (digest,), b""


def _slow(source, digest):
    time.sleep(600)


def _wait(condition):
    for _ in range(600):
        if condition():
            return True
        time.sleep(0.1)
    return False


def _start_real(rt, append, monkeypatch):
    monkeypatch.setattr(finals_ahead.multiprocessing, "get_context", SPAWN)
    digests = _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    return digests, rt.store.finals_ahead, rt.store.finals_ahead._child


def test_a_real_child_gives_no_answer_for_invalid_events_and_ends(career, monkeypatch):
    rt, append, decoded = career
    digests, ahead, child = _start_real(rt, append, monkeypatch)
    child.join(60)
    assert child.exitcode == 0
    ahead._receive()
    # The child uses the real strict model, for which these stand-ins are invalid.
    assert ahead._answers == {digest: (("run", "branch"), None) for digest in digests}
    assert _ids(rt, "D1:m4") == ["D1:m4"] and len(decoded) == 5


def _validate_with(work):
    def start(rt, append, monkeypatch, original=finals_ahead._validate):
        monkeypatch.setattr(finals_ahead, "_validate", work)
        return _start_real(rt, append, monkeypatch)
    return start


def _answer(source, answers):
    archive_workers.validated_row = _named
    finals_ahead._validate(source, answers)


def _hang(source, answers):
    archive_workers.validated_row = _slow
    finals_ahead._validate(source, answers)


def test_answers_of_a_real_child_arrive(career, monkeypatch):
    rt, append, _ = career
    digests, ahead, child = _validate_with(_answer)(rt, append, monkeypatch)
    child.join(60)
    ahead._receive()
    assert ahead._answers == {digest: (("run", "branch"), ((digest,), b"")) for digest in digests}
    assert ahead._child is None


def test_closing_the_store_ends_a_working_child_and_twice_is_harmless(career, monkeypatch):
    rt, append, _ = career
    _, _, child = _validate_with(_hang)(rt, append, monkeypatch)
    assert child.is_alive()
    rt.store.close()
    assert not child.is_alive() and child not in multiprocessing.active_children()
    rt.store.close()


def test_a_save_never_waits_for_a_child_that_does_not_start(career, monkeypatch, tmp_path):
    """The list of a long season is larger than the pipe through which the child gets it."""
    rt, _, _ = career
    ahead = finals_ahead.FinalsAhead()
    monkeypatch.setattr(finals_ahead.multiprocessing, "get_context", SPAWN)
    owner = rt.run_id, rt.branch_id
    ahead._waiting = {f"{number:064x}": owner for number in range(5000)}
    with new_processes_never_start(tmp_path):
        threads = threading.active_count()
        start = threading.Thread(target=ahead._start, args=(rt, owner), daemon=True)
        start.start()
        start.join(20)
        assert not start.is_alive(), "The Save waits for the child"
        started = time.monotonic()
        ahead.close()
        assert time.monotonic() - started < 20 and not multiprocessing.active_children()
        assert _wait(lambda: threading.active_count() == threads)


def test_a_child_ends_when_nobody_reads_its_answers(career, monkeypatch):
    rt, append, _ = career
    _, ahead, child = _validate_with(_answer)(rt, append, monkeypatch)
    ahead._reader.close()  # as when the parent was killed
    assert _wait(lambda: not child.is_alive())
    ahead._child = None


def test_the_child_gives_way_to_readers_and_goes_on_after_a_later_save(career, monkeypatch):
    rt, append, decoded = career
    monkeypatch.setattr(Child, "limit", 2)
    digests = _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    ahead = rt.store.finals_ahead
    finals_ahead.give_way(rt.store)
    assert not Child.made[0].running and ahead._child is None
    assert list(ahead._answers) == digests[:2] and list(ahead._waiting) == digests[2:] and not ahead._asked
    finals_ahead.give_way(rt.store)  # nothing runs any more
    finals_ahead.give_way(SimpleNamespace())  # a store without advance work
    monkeypatch.setattr(Child, "limit", None)
    finals_ahead.after_save(rt)
    assert Child.made[1].digests == digests[2:]
    assert _ids(rt, "D1:m4") == ["D1:m4"] and decoded == ["D1:m4"]


@pytest.mark.parametrize("reader", ["prefix", "segments", "archive"])
def test_every_reader_pool_asks_the_child_to_give_way_before_it_counts_memory(career, monkeypatch, reader):
    from beta_engine.experiment_gen2 import inspection_workers

    rt, append, _ = career
    monkeypatch.setattr(Child, "limit", 1)
    _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    counted = []

    def limit(**_):
        counted.append(Child.made[0].running)
        return 1

    monkeypatch.setattr(inspection_workers, "reader_limit", limit)
    monkeypatch.setattr(archive_workers, "reader_limit", limit)
    parts = [(n, ("digest",) * 10) for n in range(3)]
    runtime = SimpleNamespace(store=rt.store, sink=SimpleNamespace(pending={}),
                              closed={"cp.events": SimpleNamespace(base=30)})
    if reader == "prefix":
        assert inspection_workers.parallel_rows(runtime, {}, ("digest",) * 30) is None
    elif reader == "segments":
        assert inspection_workers.segment_rows(runtime, {}, parts) is None
    else:
        monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "1")
        monkeypatch.setattr(archive_workers, "L5Store", type(rt.store))
        assert archive_workers._readers(rt, 30, runtime_l5._event_model) == 1
    assert counted == [False]


def test_room_is_counted_only_without_other_helpers(monkeypatch):
    class Helper:
        pass

    children = []
    monkeypatch.setattr(inspection_budget, "resident_mib", lambda: 5900)
    monkeypatch.setattr(finals_ahead, "reader_limit", lambda **_: 2)
    monkeypatch.setattr(inspection_budget.multiprocessing, "active_children", lambda: children)
    assert finals_ahead._room()
    children.append(Helper())
    assert not finals_ahead._room()
    inspection_budget.register_helper(children[0], 100)  # a match worker counts with its size
    assert inspection_budget.held_mib() == 6000 and finals_ahead._room()
    inspection_budget.register_helper(children[0], 200)
    assert not finals_ahead._room()


def test_the_child_starts_beside_a_full_parent_of_a_long_session(monkeypatch):
    """5 GiB for the program, 2.7 GiB in the simulating process and four match workers: 2.1 GiB are free."""
    free = [2150]
    monkeypatch.setattr(inspection_budget, "resident_mib", lambda: 2700)
    monkeypatch.setattr(inspection_budget, "_available", lambda: free[0] * 1024**2)
    monkeypatch.setattr(inspection_budget, "_cpu_budget", lambda: 4)
    monkeypatch.setattr(inspection_budget.multiprocessing, "active_children", lambda: [])
    monkeypatch.delenv("SQUASH_GEN2_MAX_READERS", raising=False)
    assert finals_ahead._room()
    free[0] = finals_ahead.CHILD_MIB + finals_ahead.FREE_MIB
    assert finals_ahead._room()
    free[0] -= 1
    assert not finals_ahead._room()


@pytest.mark.parametrize("read", ["lookup", "prefix", "page"])
def test_the_active_reads_also_ask_the_child_to_give_way(career, monkeypatch, read):
    import asyncio

    from beta_engine.experiment_gen2 import active_read

    rt, append, _ = career
    monkeypatch.setattr(Child, "limit", 1)
    _segment(rt, append, "D1")
    finals_ahead.after_save(rt)

    class Counted(Exception):
        pass

    def count():
        assert not Child.made[0].running
        raise Counted

    rt.pending = rt.sink.pending = {}
    monkeypatch.setattr(active_read.workers, "_workers", count)
    monkeypatch.setattr(active_read, "_locate", lambda *_: (0, ()))
    monkeypatch.setattr(active_read, "_require_same", lambda *_: None)
    monkeypatch.setattr(active_read, "_version", lambda _: 1)
    if read == "lookup":
        work = active_read._lookup(rt, "D1", "digest", 1, "token")
    elif read == "prefix":
        work = active_read._parallel_prefix(rt, {}, ("digest",) * 30)
    else:
        work = active_read.ActiveRead(rt).page(rt, None, "token", (0, 1))
    with pytest.raises(Counted):
        asyncio.run(work)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals; Windows ends a process directly")
def test_a_stuck_child_never_blocks_its_end(career, monkeypatch):
    """A stopped process ignores the polite end, so waiting for it would never return."""
    rt, append, _ = career
    _, _, child = _validate_with(_hang)(rt, append, monkeypatch)
    os.kill(child.pid, signal.SIGSTOP)
    monkeypatch.setattr(finals_ahead.end_process, "__kwdefaults__", {"patience": 0.5})
    started = time.monotonic()
    rt.store.close()
    assert time.monotonic() - started < 20 and not child.is_alive()


def test_a_child_that_cannot_be_ended_is_reported_and_left_behind(caplog):
    calls = []
    child = SimpleNamespace(pid=7, is_alive=lambda: True, terminate=lambda: calls.append("terminate"),
                            kill=lambda: calls.append("kill"), join=lambda seconds: calls.append(seconds))
    assert not finals_ahead.end_process(child, patience=1)
    assert calls == ["terminate", 1, "kill", 1] and "7 did not end" in caplog.text


def test_a_refused_end_never_reaches_the_reader(career, monkeypatch, caplog):
    """Windows refuses to end a process that is ending already."""
    def refuse():
        raise PermissionError

    states = iter((True, False))
    child = SimpleNamespace(pid=7, is_alive=lambda: next(states), terminate=lambda: None, kill=refuse,
                            join=lambda seconds: None)
    assert finals_ahead.end_process(child, patience=1)
    rt, append, _ = career
    _segment(rt, append, "D1")
    finals_ahead.after_save(rt)
    monkeypatch.setattr(rt.store.finals_ahead, "pause", lambda: 1 / 0)
    finals_ahead.give_way(rt.store)
    assert "not paused: ZeroDivisionError" in caplog.text
