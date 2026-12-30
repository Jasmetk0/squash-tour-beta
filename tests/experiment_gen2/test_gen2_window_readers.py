"""Children that decode the open part of a career may only spare the load work."""

import json
import multiprocessing
import os
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import closing, nullcontext
from contextvars import copy_context
from functools import partial
from types import SimpleNamespace

import pytest

from beta_engine.domain.matches.models import MatchResult
from beta_engine.experiment_gen2 import (
    archive_workers,
    graph_codec,
    history_lookup,
    inspection_budget,
    load_readers,
    match_rng,
    runtime_l5,
    window_readers,
)
from beta_engine.experiment_gen2.compact_history import _content
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.stuck_helpers import new_processes_never_start

SWITCHES = {"G2_L5": "1", "G2_INCR": "1", "G2_K27": "1", "SQUASH_GEN2_CPP_CANONICAL": "on", "G2_CPP_CANONICAL": "on",
            "SQUASH_GEN2_COMPACT_HISTORY": "1", "SQUASH_GEN2_SHARED_FIELD_SETS": "1"}


def _identity(path):
    with closing(sqlite3.connect(path)) as db:
        (header,) = db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()
    header = json.loads(header)
    return header["run_id"], header["branch_id"]


def _play_open_week(path):
    """Every match of the current week, without the transition that would close its events."""
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from tools import bench_fax_v03_full_season as bench

    run, branch = _identity(path)
    with (closing(L5Store(path, run_id=run)) as store,
          closing(runtime_l5.L5Runtime.open(store, run, branch)) as rt):
        number = 1000

        def step(action, command, **kwargs):
            nonlocal number
            number += 1
            return bench._exec_and_save(rt, action, command, save_id=f"rev-{number:06d}", timers={}, **kwargs)

        while due := bench.native_entry_portfolio.pending(rt):
            step("resolve-live-entry", due["command_id"], data=due["data"])
        while (slot := slot_inspection(rt.state, rt.cp)) and slot.get("remaining"):
            step("next-slot", f"open-slot-{number}")


@pytest.fixture(scope="module")
def source(tmp_path_factory):
    """A real career in the middle of a season, with its own random numbers and arithmetic."""
    if graph_codec.graph_codec(MatchResult) is None:
        pytest.skip("needs the compiled extension")
    from beta_engine.experiment_gen2 import native_creation
    from tools.make_gen2_recovery_depth import generate

    folder = tmp_path_factory.mktemp("window") / "career"
    path = folder / "source.sqlite"
    with pytest.MonkeyPatch.context() as patch:
        for name in ("SQUASH_GEN2_CPP_CANONICAL", "SQUASH_GEN2_COMPACT_HISTORY"):
            patch.setenv(name, SWITCHES[name])
        patch.setattr(native_creation, "create", partial(
            native_creation.create, weekly_rng="sport-rng.v3", numerics="sport-math.v3.candidate.1"))
        before = dict(os.environ)
        try:
            generate(folder, last=7)
            _play_open_week(path)
        finally:
            os.environ.clear()
            os.environ.update(before)
    return path


@pytest.fixture
def career(source, tmp_path, monkeypatch):
    path = tmp_path / "career.sqlite"
    with closing(sqlite3.connect(source)) as db, closing(sqlite3.connect(path)) as copy:
        db.backup(copy)
    run, branch = _identity(path)
    for name, value in SWITCHES.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(window_readers.FLAG, "1")
    monkeypatch.setattr(window_readers, "MIN_STORED_BYTES", 0)
    monkeypatch.setattr(window_readers, "_children", lambda _: 1)
    return SimpleNamespace(path=path, run=run, branch=branch)


def _open(career):
    """What a load gives: the head, the exact content of every open event and their digests."""
    with (closing(L5Store(career.path, run_id=career.run)) as store,
          closing(runtime_l5.L5Runtime.open(store, career.run, career.branch)) as rt):
        window = rt.windows["cp.events"]
        # Named shared sets are compared as well, objects like enum members by identity.
        texts = [rt._canonical_text(event) for event in window.objs]
        contents = [_content([m.result for m in getattr(event, "accepted", ())]) for event in window.objs]
        names = [_names(event) for event in window.objs]
        assert sum(len(getattr(event, "accepted", ())) for event in window.objs) > 3
        return rt.head_root, texts, contents, names, list(window.digests)


def _names(value):
    if isinstance(value, (tuple, list)):
        return [_names(item) for item in value]
    if hasattr(value, "model_fields_set"):
        return type(value), sorted(value.model_fields_set), [_names(item) for item in value.__dict__.values()]
    return type(value)


@pytest.fixture
def expected(career, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setenv(window_readers.FLAG, "0")
        return _open(career)


@pytest.fixture
def child(monkeypatch):
    """The work of a child in a thread, one event after the other."""
    state = SimpleNamespace(go=threading.Event(), asked=[], pools=[], used=[], decoded=window_readers._decoded)
    unpacked = window_readers.unpacked

    def decoded(digest):
        state.go.wait(30)
        state.asked.append(digest)
        return state.decoded(digest)

    def pool(max_workers, initializer, initargs, **_):
        state.pools.append(ThreadPoolExecutor(max_workers, initializer=initializer, initargs=initargs))
        return state.pools[-1]

    def start(source):  # the encoder scope of a child lasts as long as its process
        load_readers._store = L5Store.inspection_reader(source.path, source.run_id, source.identity)

    def used(codec, answer):
        state.used.append(answer)
        return unpacked(codec, answer)

    monkeypatch.setattr(load_readers, "_start", start)
    monkeypatch.setattr(load_readers, "end_readers", lambda _: state.go.set())
    monkeypatch.setattr(load_readers, "ProcessPoolExecutor", pool)
    monkeypatch.setattr(window_readers, "_decoded", decoded)
    monkeypatch.setattr(window_readers, "unpacked", used)
    state.go.set()
    yield state
    state.go.set()


def test_the_models_of_a_child_are_the_ones_of_the_load(career, expected, child):
    assert _open(career) == expected
    assert child.used and set(child.asked) <= set(expected[4]) and len(child.pools) == 1


def test_the_load_decodes_what_no_child_has(career, expected, child, monkeypatch):
    child.go.clear()
    monkeypatch.setattr(window_readers, "SPARE", 0)
    decode, last = history_lookup.decode_checkpoint_event, expected[1][-1].encode()

    def decoding(raw, model):
        if raw == last:
            child.go.set()  # the child has waited with the first event until now
        return decode(raw, model)

    monkeypatch.setattr(history_lookup, "decode_checkpoint_event", decoding)
    assert _open(career) == expected
    assert child.asked[0] == expected[4][0] and expected[4][-1] not in child.asked


@pytest.mark.parametrize("answer", [
    None, "odd", (b"other build", b"", []), BrokenProcessPool("killed"), OSError("no memory"), "another event",
    "damaged"])
def test_any_other_answer_leaves_the_work_to_the_load(career, expected, child, answer):
    real = child.decoded

    def wrong(digest):
        if isinstance(answer, Exception):
            raise answer
        if answer == "another event":
            return real(next(other for other in expected[4] if other != digest))
        if answer == "damaged":
            signature, rest, graphs = real(digest)
            return signature, rest[:-20], graphs
        return answer

    child.decoded = wrong
    assert _open(career) == expected
    assert len(child.pools) == 1


@pytest.mark.parametrize("damage, error", [("UPDATE l5_blobs SET body=x'00' WHERE digest=?", "truncated"),
                                           ("DELETE FROM l5_blobs WHERE digest=?", "missing")])
@pytest.mark.parametrize("position", [0, -1])
def test_damage_fails_like_without_children(career, expected, child, monkeypatch, damage, error, position):
    with closing(sqlite3.connect(career.path)) as db, db:
        db.execute(damage, (expected[4][position],))
    messages = []
    for flag in ("0", "1"):
        monkeypatch.setenv(window_readers.FLAG, flag)
        with pytest.raises(G2IntegrityError, match=error) as caught:
            _open(career)
        messages.append(str(caught.value))
    assert messages[0] == messages[1]


def test_an_invalid_event_fails_like_without_children(career, expected, child, monkeypatch):
    original, bad = history_lookup.decode_checkpoint_event, expected[1][-1]

    def decode(raw, model):
        if raw == bad.encode():
            raise ValueError("invalid event")
        return original(raw, model)

    monkeypatch.setattr(history_lookup, "decode_checkpoint_event", decode)
    with pytest.raises(ValueError, match="invalid event"):
        _open(career)
    assert child.pools


@pytest.mark.parametrize("change", ["off", "small", "memory", "python"])
def test_nothing_starts_without_its_conditions(career, expected, child, monkeypatch, change):
    if change == "off":
        monkeypatch.delenv(window_readers.FLAG)
    elif change == "small":
        monkeypatch.setattr(window_readers, "MIN_STORED_BYTES", 2**40)
    elif change == "memory":
        monkeypatch.setattr(window_readers, "_children", lambda _: 0)
    else:
        monkeypatch.setenv("G2_CPP_CANONICAL", "off")
    assert _open(career)[0] == expected[0]
    assert not child.pools


def test_no_child_starts_without_compacted_history(career, monkeypatch):
    started, ordinary = [], window_readers._WindowReaders
    monkeypatch.setattr(window_readers, "_WindowReaders", lambda *args: started.append(args) or ordinary(*args))
    expected = _open(career)
    assert len(started) == 1
    monkeypatch.setenv("SQUASH_GEN2_COMPACT_HISTORY", "0")
    for shared in "10":
        monkeypatch.setenv("SQUASH_GEN2_SHARED_FIELD_SETS", shared)
        assert _open(career)[:2] == expected[:2]
    assert len(started) == 1


def test_children_fit_beside_the_load(monkeypatch):
    monkeypatch.setattr(window_readers, "other_helpers", list)
    monkeypatch.setattr(inspection_budget, "_stalled", False)
    monkeypatch.delenv("SQUASH_GEN2_MAX_READERS", raising=False)
    # Free memory, processors, already held, growth of the load: how many children.
    for free, processors, held, parent, expected in (
            (12000, 4, 400, 2700, 2), (5120, 4, 400, 2700, 1), (3900, 4, 400, 2700, 0), (12000, 2, 400, 2700, 1),
            (12000, 1, 400, 2700, 0), (12000, 4, 4300, 2700, 0), (12000, 4, None, 2700, 0)):
        monkeypatch.setattr(inspection_budget, "_available", lambda free=free: free * 2**20)
        monkeypatch.setattr(inspection_budget, "_cpu_budget", lambda processors=processors: processors)
        monkeypatch.setattr(window_readers, "held_mib", lambda held=held: held)
        assert window_readers._children(parent) == expected
    monkeypatch.setattr(window_readers, "other_helpers", lambda: [object()])
    assert window_readers._children(2700) == 0


def _never_answers(*_):
    time.sleep(3600)


@pytest.mark.parametrize("stuck", [None, "start", "event"])
def test_real_children(career, expected, monkeypatch, tmp_path, stuck):
    monkeypatch.setattr(window_readers, "STALL_SECONDS", 5 if stuck else 60)
    monkeypatch.setattr(inspection_budget, "_stalled", False)
    used, unpacked = [], window_readers.unpacked
    monkeypatch.setattr(window_readers, "unpacked", lambda *args: used.append(1) or unpacked(*args))
    if stuck == "event":
        monkeypatch.setattr(window_readers, "_decoded", _never_answers)
    with new_processes_never_start(tmp_path) if stuck == "start" else nullcontext():
        assert _open(career) == expected
    assert not multiprocessing.active_children()
    assert bool(used) is (stuck is None) and inspection_budget._stalled is (stuck is not None)


def test_an_unusual_result_travels_as_a_pickle():
    codec = SimpleNamespace(encode=lambda _: None, signature=b"same")
    result = MatchResult.model_construct(match_id="m")
    answer = window_readers.packed(codec, (result, 1))
    assert answer[2] == []
    (event, results) = window_readers.unpacked(codec, answer)
    assert event == (result, 1) and results == []


def test_a_child_uses_the_arithmetic_of_the_career(career, monkeypatch):
    from beta_engine.core import sport_arithmetic

    monkeypatch.setenv(window_readers.FLAG, "0")
    monkeypatch.setattr(load_readers, "end_with_parent", lambda: None)
    with (closing(L5Store(career.path, run_id=career.run)) as store,
          closing(runtime_l5.L5Runtime.open(store, career.run, career.branch)) as rt):
        source = archive_workers.archive_of(rt)
        assert source.stream == runtime_l5.world_stream(rt.world) and source.stream.numerics is not None
        inside = []

        def look(*_):
            inside.append((match_rng.current_stream(), sport_arithmetic._ops.get() is not None))
            return ()

        def in_a_child():
            load_readers._start(source)
            look()
            for scope in reversed(load_readers._scopes):
                scope.__exit__(None, None, None)
            load_readers._store.close()

        copy_context().run(in_a_child)
        monkeypatch.setattr(archive_workers, "validated_match_ids", look)
        with pytest.raises(KeyError):  # this stand-in has read nothing
            archive_workers.validated_row(source, "digest")
    assert inside == [(source.stream, True)] * 2


def test_restore_gives_the_same_career(career, child, monkeypatch, tmp_path):
    with closing(sqlite3.connect(career.path)) as db:
        (target,) = db.execute("SELECT revision_id FROM l5_revisions ORDER BY sequence DESC LIMIT 1 OFFSET 2").fetchone()
    roots = []
    for flag in ("0", "1"):
        path = tmp_path / f"restored-{flag}.sqlite"
        with closing(sqlite3.connect(career.path)) as db, closing(sqlite3.connect(path)) as copy:
            db.backup(copy)
        monkeypatch.setenv(window_readers.FLAG, flag)
        with (closing(L5Store(path, run_id=career.run)) as store,
              closing(runtime_l5.L5Runtime.open(store, career.run, career.branch)) as rt):
            child.used.clear()
            roots.append((rt.restore(target, "rev-restored"), rt.head_root))
            assert bool(child.used) is (flag == "1")
    assert roots[0] == roots[1]


def _quick(_):
    pass


def _large(size):
    return b"x" * size


def test_a_child_that_ends_in_the_middle_of_an_answer_never_blocks_the_load(monkeypatch):
    monkeypatch.setattr(load_readers, "_start", _quick)
    for _ in range(3):
        readers = load_readers.ReaderPool(None, 1)
        readers.pool.submit(_large, 1).result(60)
        readers.pool.submit(_large, 2**28)
        reader = readers.pool._result_queue._reader
        assert reader.poll(60)  # the answer has begun, and is far too large to be complete
        ending = threading.Thread(target=readers.stop, daemon=True)
        ending.start()
        ending.join(60)
        assert not ending.is_alive()
    assert not multiprocessing.active_children()
