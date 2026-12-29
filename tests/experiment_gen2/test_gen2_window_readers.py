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
from types import SimpleNamespace

import pytest

from beta_engine.domain.matches.models import MatchResult
from beta_engine.experiment_gen2 import (
    graph_codec,
    history_lookup,
    inspection_budget,
    load_readers,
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
    """A real career in the middle of a season."""
    if graph_codec.graph_codec(MatchResult) is None:
        pytest.skip("needs the compiled extension")
    from tools.make_gen2_recovery_depth import generate

    folder = tmp_path_factory.mktemp("window") / "career"
    path = folder / "source.sqlite"
    with pytest.MonkeyPatch.context() as patch:
        for name in ("SQUASH_GEN2_CPP_CANONICAL", "SQUASH_GEN2_COMPACT_HISTORY"):
            patch.setenv(name, SWITCHES[name])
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
    monkeypatch.setattr(load_readers, "_children", lambda: 1)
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
    threading.Timer(1, child.go.set).start()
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
        monkeypatch.setattr(load_readers, "_children", lambda: 0)
    else:
        monkeypatch.setenv("G2_CPP_CANONICAL", "off")
    assert _open(career)[0] == expected[0]
    assert not child.pools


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
