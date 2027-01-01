"""Matches of one slot played in child processes: equal results, order, failures and Saves."""

import json
import logging
import multiprocessing
import os
import pickle
import subprocess
import sys
import threading
import time
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.domain.matches.models import MatchResult
from beta_engine.domain.tournaments.calendar_global_slots import slot_match_source
from beta_engine.experiment_gen2 import inspection_budget, match_workers
from beta_engine.experiment_gen2.graph_codec import graph_codec
from beta_engine.experiment_gen2.ledger import G2IntegrityError


try:
    from beta_engine.experiment_gen2 import _g2_canonical as native
except ImportError:
    native = None


def _tasks(count):
    from tools.bench_match_engine import build_cases

    return [(case.context, case.simulation_seed, case.snapshot_hash, case.effective_match_health)
            for case in build_cases(count)]


def _wait(workers):
    deadline = time.monotonic() + 60
    while not all(child.ready or child.connection.poll() for child in workers.children):
        assert time.monotonic() < deadline
        time.sleep(0.01)


@pytest.fixture
def workers():
    pool = match_workers.MatchWorkers(2, match_workers._settings())
    try:
        yield pool
    finally:
        processes = [child.process for child in pool.children]
        pool.close()
        assert not any(process.is_alive() for process in processes)


def _text(results):
    return [result.model_dump_json() for result in results]


def test_saved_stream_per_task_and_reused_preview(workers):
    from beta_engine.domain.players.sport_rng_v3 import VERSION, SportStream

    stream = SportStream(version=VERSION, seed=803, numerics="sport-math.v3.candidate.1")
    slot, prepare, _, legacy = _slot(2)
    _wait(workers)
    workers.begin(slot, slot.remaining, prepare, stream=stream)
    played = _collect(workers.play(slot, slot.remaining, prepare, verify=True, stream=stream))
    assert workers.played == 2 and played != legacy
    workers.begin(slot, slot.remaining, prepare, stream=stream)
    # Even identical slot objects cannot reuse a preview for another contract.
    assert _collect(workers.play(slot, slot.remaining, prepare)) == legacy


def test_results_are_equal_and_ordered(workers):
    tasks = _tasks(7)
    expected = [match_workers._play(*task) for task in tasks]
    early = workers.results(tasks)  # whether or not a child is ready yet
    _wait(workers)
    before = workers.played
    for verify in (False, True):
        results = workers.results(tasks, verify=verify)
        assert results == expected and _text(results) == _text(expected) == _text(early)
        assert [type(result) for result in results] == [MatchResult] * 7
    assert workers.played == before + 14  # none of them in this process
    assert workers.results([]) == []


def test_fingerprints_of_children_belong_to_their_very_results(workers, monkeypatch):
    from beta_engine.domain.players import calendar_match_state as state

    tasks, known = _tasks(3), {}
    _wait(workers)
    results = workers.results(tasks, fingerprints=known)
    expected = [state._result_fingerprint(result, None) for result in results]
    assert [known[id(result)] for result in results] == list(zip(results, expected))
    token = state.played_fingerprints.set({id(results[0]): (results[0], "known"), id(results[1]): (results[2], "x")})
    try:
        assert state._result_fingerprint(results[0], None) == "known"
        assert state._result_fingerprint(results[1], None) == expected[1]  # another object
        assert state._result_fingerprint(results[0].model_copy(), None) == expected[0]
    finally:
        state.played_fingerprints.reset(token)
    reply = match_workers._Child.reply
    monkeypatch.setattr(match_workers._Child, "reply", lambda self: (data := reply(self)) and b"f" * 32 + data[32:])
    with pytest.raises(G2IntegrityError, match="another match"):
        workers.results(tasks[:2], verify=True)


@pytest.mark.parametrize("with_stream", [False, True])
def test_a_lost_child_is_replaced_by_this_process(workers, caplog, with_stream):
    from beta_engine.domain.players.sport_rng_v3 import VERSION, SportStream

    tasks = _tasks(5)
    if with_stream:
        stream = SportStream(version=VERSION, seed=803, numerics="sport-math.v3.candidate.1")
        tasks = [(*task, stream) for task in tasks]
    _wait(workers)
    workers.results(tasks[:2])
    workers.children[0].process.terminate()
    workers.children[0].process.join()
    with caplog.at_level(logging.WARNING):
        assert workers.results(tasks) == [match_workers._play(*task) for task in tasks]
    assert len(workers.children) == 1 and "match worker stopped" in caplog.text
    workers.children[0].process.terminate()
    workers.children[0].process.join()
    assert workers.results(tasks) == [match_workers._play(*task) for task in tasks]
    assert not workers.children and workers.results(tasks) is None


@pytest.mark.parametrize("fault", ("damaged", "late"))
def test_a_damaged_or_missing_answer_is_calculated_here(workers, monkeypatch, caplog, fault):
    tasks = _tasks(4)
    _wait(workers)
    workers.results(tasks[:2])
    child = workers.children[0]
    if fault == "damaged":
        monkeypatch.setattr(match_workers._Child, "reply", _damaged(child, match_workers._Child.reply))
    else:
        monkeypatch.setattr(child, "late", lambda: bool(child.queue))
    assert workers.results(tasks) == [match_workers._play(*task) for task in tasks]
    assert child not in workers.children
    assert ("OSError" if fault == "damaged" else "TimeoutError") in caplog.text


def _damaged(broken, reply):
    def answer(self):
        if self is not broken:
            return reply(self)
        assert self.ready
        real = self.connection
        self.connection = SimpleNamespace(recv_bytes=lambda: real.recv_bytes()[:-1] + b"?")
        try:
            return reply(self)
        finally:
            self.connection = real

    return answer


@pytest.mark.parametrize("answer", (
    lambda result: match_workers._packed(graph_codec(MatchResult), result),
    lambda result: match_workers._packed(None, result)), ids=("graph", "pickle"))
def test_a_wrong_result_is_never_accepted(workers, monkeypatch, answer):
    tasks = _tasks(3)
    _wait(workers)
    other = answer(match_workers._play(*tasks[2]))
    monkeypatch.setattr(match_workers._Child, "reply", _replaced(other))
    with pytest.raises(G2IntegrityError, match="another match"):
        workers.results(tasks[:2], verify=True)
    assert not workers.children


def test_an_unknown_object_is_never_accepted(workers, monkeypatch):
    _wait(workers)
    monkeypatch.setattr(match_workers._Child, "reply", _replaced(b"f" * 32 + b"p" + pickle.dumps({"winner": "A"})))
    with pytest.raises(G2IntegrityError, match="something else"):
        workers.results(_tasks(2))


def _replaced(payload, reply=match_workers._Child.reply):
    return lambda self: None if reply(self) is None else payload


def _slot(count):
    """A slot whose prepared inputs are the tasks themselves."""
    tasks = _tasks(count)
    items = tuple(SimpleNamespace(match_id=str(index), seed=task[1], health=task[3])
                  for index, task in enumerate(tasks))
    prepared = []

    def prepare(slot, item):
        prepared.append(item.match_id)
        context, _, anchor, _ = tasks[int(item.match_id)]
        return context, {"id": item.match_id}, anchor

    return SimpleNamespace(remaining=items), prepare, prepared, [match_workers._play(*task) for task in tasks]


def _collect(played):
    rows = sorted(played, key=lambda row: row[0])
    assert [inputs["id"] for _, (_, inputs, _), _ in rows] == [str(index) for index, _, _ in rows]
    return [result for _, _, result in rows]


def test_a_previewed_slot_starts_early_and_is_taken_over_once(workers):
    slot, prepare, prepared, expected = _slot(6)
    _wait(workers)
    workers.begin(slot, slot.remaining, prepare)
    assert [len(child.queue) for child in workers.children] == [3, 3] and len(prepared) == 6
    before = workers.played
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected
    assert len(prepared) == 6 and workers.played == before + 6
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected and len(prepared) == 12


def test_a_slot_is_finished_only_when_all_of_exactly_it_has_been_collected(workers):
    slot, prepare, _, expected = _slot(1)
    _wait(workers)
    assert not workers.finished(slot, slot.remaining)
    workers.begin(slot, slot.remaining, prepare)
    assert not workers.finished(slot, slot.remaining)  # nobody waits for it
    while not workers.collect(slot):
        time.sleep(0.01)
    other = _slot(1)[0]
    assert workers.finished(slot, slot.remaining)
    assert not (workers.finished(other, slot.remaining) or workers.finished(slot, other.remaining)
                or workers.finished(slot, ()))
    before = workers.played
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected and workers.played == before + 1
    assert not workers.finished(slot, slot.remaining)


@pytest.mark.parametrize("change", ("slot", "items", "results"))
def test_an_abandoned_preview_never_answers_for_another_slot(workers, change):
    old, prepare_old, _, _ = _slot(5)
    slot, prepare, prepared, expected = _slot(4)
    slot.remaining = slot.remaining[::-1]
    expected.reverse()
    _wait(workers)
    workers.begin(old, old.remaining, prepare_old)
    if change == "slot":
        played = [result for _, _, result in sorted(workers.play(slot, slot.remaining, prepare), key=lambda row: row[0])]
        assert played == expected and len(prepared) == 4
    elif change == "items":  # the same slot, but one match has a walkover meanwhile
        rows = dict((index, result) for index, _, result in workers.play(old, old.remaining[1:3], prepare_old))
        assert [rows[0], rows[1]] == [match_workers._play(*task) for task in _tasks(5)[1:3]]
    else:
        assert workers.results(_tasks(4)) == expected[::-1]
    assert not any(child.queue for child in workers.children) or workers.results(_tasks(2)) == expected[::-1][:2]


def test_a_preview_hands_out_a_limited_number_of_matches(workers):
    slot, prepare, _, expected = _slot(2 * match_workers.AHEAD + 3)
    _wait(workers)
    workers.begin(slot, slot.remaining, prepare)
    assert [len(child.queue) for child in workers.children] == [match_workers.AHEAD] * 2
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected


def _all_answered(workers, count):
    """Until the children have nothing left to play. Their answers stay in the pipes."""
    deadline = time.monotonic() + 60
    while sum(child.connection.poll() for child in workers.children) < min(count, len(workers.children)):
        assert time.monotonic() < deadline
        time.sleep(0.01)


def test_the_same_preview_once_more_keeps_what_was_played(workers):
    slot, prepare, prepared, expected = _slot(6)
    _wait(workers)
    workers.begin(slot, slot.remaining, prepare)
    turn = workers._begun[3]
    _all_answered(workers, 6)
    workers.begin(slot, slot.remaining, prepare)
    assert workers._begun[3] is turn and len(prepared) == 6
    assert [len(child.queue) for child in workers.children] == [3, 3]
    before = workers.played
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected and workers.played == before + 6


def test_another_preview_does_not_wait_behind_an_abandoned_one(workers):
    count = 2 * match_workers.AHEAD
    old, prepare_old, _, _ = _slot(count)
    slot, prepare, _, expected = _slot(4)
    _wait(workers)
    workers.begin(old, old.remaining, prepare_old)
    abandoned = workers._begun[3]
    assert not abandoned.waiting
    deadline = time.monotonic() + 60
    while sum(turn is abandoned for child in workers.children for turn, _ in child.queue) > 4:
        assert time.monotonic() < deadline
        workers.begin(slot, list(slot.remaining), prepare)
        workers._begun = None  # every time as if for the first time
        time.sleep(0.05)
    workers.begin(slot, slot.remaining, prepare)
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected


def test_reading_a_preview_for_long_ends_no_child(workers, monkeypatch):
    old, prepare_old, _, _ = _slot(4)
    slot, prepare, _, expected = _slot(5)
    _wait(workers)
    workers.begin(old, old.remaining, prepare_old)
    _all_answered(workers, 4)
    for child in workers.children:
        child.since -= match_workers.MATCH_SECONDS + 1
    workers.begin(slot, slot.remaining, prepare)
    assert len(workers.children) == 2
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected and len(workers.children) == 2


def _until_answered(children):
    deadline = time.monotonic() + 60
    while not all(child.connection.poll() for child in children):
        assert time.monotonic() < deadline
        time.sleep(0.01)


def _collected(workers, slot):
    deadline = time.monotonic() + 60
    while (played := workers.collect(slot)) is False:
        assert time.monotonic() < deadline
        time.sleep(0.01)
    return played


def test_all_matches_of_a_preview_are_played_while_somebody_collects(workers):
    count = 2 * match_workers.AHEAD + 3
    slot, prepare, prepared, expected = _slot(count)
    _wait(workers)
    assert workers.collect(slot) is None
    workers.begin(slot, slot.remaining, prepare)
    assert _collected(workers, slot) is True
    workers.begin(slot, slot.remaining, prepare)  # the Preview of the click
    assert workers.collect(slot) is True and not any(child.queue for child in workers.children)
    before = workers.played
    with pytest.MonkeyPatch.context() as here:
        here.setattr(match_workers, "_play", lambda *_: pytest.fail("played once more"))
        assert _collect(workers.play(slot, slot.remaining, prepare)) == expected
    assert len(prepared) == count and workers.played == before + count and workers.collect(slot) is None


def test_matches_collected_only_in_part_are_completed(workers):
    slot, prepare, _, expected = _slot(7)
    _wait(workers)
    workers.begin(slot, slot.remaining, prepare)
    while not workers._begun[3].replies:
        workers.collect(slot)
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected


def test_collecting_is_for_the_very_slot_and_reading_it_late_ends_no_child(workers, monkeypatch):
    slot, prepare, _, expected = _slot(12)
    _wait(workers)
    workers.begin(slot, slot.remaining, prepare)
    assert workers.collect(_slot(12)[0]) is None
    while len(workers._begun[3].replies) < 2:
        workers.collect(slot)
    played = workers.play(slot, slot.remaining, prepare)
    rows, clock = [next(played)], time.monotonic
    _until_answered([child for child in workers.children if child.queue])
    monkeypatch.setattr(time, "monotonic", lambda: clock() + 2 * match_workers.MATCH_SECONDS)  # the first took long
    assert _collect([*rows, *played]) == expected and len(workers.children) == 2


def test_a_pipe_that_fails_when_it_is_asked_ends_only_its_child(workers, monkeypatch, caplog):
    slot, prepare, _, expected = _slot(6)
    _wait(workers)
    workers.begin(slot, slot.remaining, prepare)
    broken, other = workers.children
    connection = SimpleNamespace(poll=lambda: (_ for _ in ()).throw(BrokenPipeError()), close=broken.connection.close)
    monkeypatch.setattr(broken, "connection", connection)  # as Windows does for a child that is gone
    assert _collected(workers, slot) is True and workers.children == [other]
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected


def test_a_child_lost_while_collecting_costs_no_match(workers, caplog):
    slot, prepare, _, expected = _slot(6)
    _wait(workers)
    workers.begin(slot, slot.remaining, prepare)
    workers.children[0].process.kill()
    assert _collected(workers, slot) is True and len(workers.children) == 1
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected


@pytest.fixture
def serving(monkeypatch):
    """A child as a thread of this process: its pipe and the matches it has begun."""
    begun, play = [], match_workers._play

    def counted(*task):
        begun.append(task[1])
        return play(*task)

    monkeypatch.setattr(match_workers, "_play", counted)
    ours, theirs = multiprocessing.Pipe()
    child = threading.Thread(target=match_workers._serve, args=(theirs,), daemon=True)
    child.start()
    assert ours.recv_bytes().startswith(match_workers._READY)
    yield ours, begun, child
    ours.close()
    child.join(60)
    assert not child.is_alive()
    # ``theirs`` stays open: its sender thread may just be writing, and with the number of a closed pipe used again
    # that answer would arrive in the pipe of a later test. Nobody reads it here, so the sender ends by itself.


def test_a_child_plays_on_while_nobody_reads_its_answers(serving):
    ours, begun, _ = serving
    tasks = _tasks(5)
    for task in tasks:
        ours.send_bytes(pickle.dumps(task))
    deadline = time.monotonic() + 60
    while len(begun) < 5:
        assert time.monotonic() < deadline
        time.sleep(0.01)
    seeds = [task[1] for task in tasks]
    assert begun == seeds
    answers = [ours.recv_bytes() for _ in tasks]
    assert sum(map(len, answers[1:])) > 65536  # more than a pipe holds
    codec = graph_codec(MatchResult)
    for task, answer in zip(tasks, answers, strict=True):
        body = answer[65:]
        result = codec.decode(body) if answer[64:65] == match_workers._GRAPH else pickle.loads(body)
        assert result == match_workers._play(*task)


def test_a_child_without_a_parent_drops_the_matches_it_has_not_begun(serving, monkeypatch):
    ours, begun, child = serving
    held, going = threading.Event(), threading.Event()
    play = match_workers._play

    def slow(*task):
        held.set()
        assert going.wait(60)
        return play(*task)

    monkeypatch.setattr(match_workers, "_play", slow)
    receiver = [thread for thread in threading.enumerate() if "_receive" in thread.name]
    for task in _tasks(5):
        ours.send_bytes(pickle.dumps(task))
    assert held.wait(60)
    ours.close()
    for thread in receiver:
        thread.join(60)
        assert not thread.is_alive()
    going.set()
    child.join(60)
    assert not child.is_alive() and len(begun) == 1


def test_a_caller_that_stops_early_leaves_usable_children(workers):
    slot, prepare, _, expected = _slot(6)
    _wait(workers)
    played = workers.play(slot, slot.remaining, prepare)
    next(iter(played))
    played.close()
    assert len(workers.children) == 2
    assert _collect(workers.play(slot, slot.remaining, prepare)) == expected and len(workers.children) == 2


def test_an_interruption_leaves_no_child_with_an_open_match(workers, monkeypatch):
    _wait(workers)
    processes = [child.process for child in workers.children]
    monkeypatch.setattr(match_workers.MatchWorkers, "_result", _interrupted)
    with pytest.raises(KeyboardInterrupt):
        workers.results(_tasks(4))
    monkeypatch.undo()
    assert not workers.children and not any(process.is_alive() for process in processes)


def test_an_interrupted_preview_leaves_the_slot_to_execute(workers, monkeypatch):
    slot, prepare, _, expected = _slot(4)
    _wait(workers)
    monkeypatch.setattr(match_workers._Child, "request", _interrupted)
    with pytest.raises(KeyboardInterrupt):
        workers.begin(slot, slot.remaining, prepare)
    monkeypatch.undo()
    assert not workers.children and workers.play(slot, slot.remaining, prepare) is None


def test_children_that_vanish_during_a_slot_cost_no_match(workers):
    slot, prepare, _, expected = _slot(6)
    _wait(workers)
    played = workers.play(slot, slot.remaining, prepare)
    first = next(iter(played))
    workers.close()  # another thread closes a store
    assert _collect([first, *played]) == expected


def _interrupted(*_):
    raise KeyboardInterrupt


def test_children_belong_to_the_playing_store_and_never_to_a_replay(monkeypatch):
    class Store:
        pass

    started, room = [], [0]

    class Workers:
        def __init__(self, count, settings):
            self.settings, self.closed, self.children = settings, False, [None]
            started.append(self)

        def close(self):
            self.closed = True

        def play(self, slot, items, prepare, *, verify, history, fingerprints, stream):
            assert stream is None
            return items, verify

    monkeypatch.setattr(match_workers, "MatchWorkers", Workers)
    monkeypatch.setattr(match_workers, "_count", lambda: room[0])
    monkeypatch.setattr(match_workers, "_WORKERS", None)
    monkeypatch.setattr(match_workers, "_OWNER", None)
    first, second = (SimpleNamespace(store=Store(), world=None, _replay=False, _field_sets=None) for _ in range(2))
    replay = SimpleNamespace(store=Store(), _replay=True)
    monkeypatch.delenv(match_workers.FLAG, raising=False)
    match_workers.prepare(first)
    monkeypatch.setenv(match_workers.FLAG, "1")
    match_workers.prepare(replay)
    match_workers.prepare(first)  # no room now, a later slot asks again
    assert not started and match_workers._WORKERS is None
    room[0] = 2
    match_workers.prepare(first)
    match_workers.prepare(first)
    match_workers.prepare(second)
    assert len(started) == 1
    with match_workers.active_match_workers(replay):
        assert slot_match_source.get() is None
    with match_workers.active_match_workers(second) as playing:
        assert playing and slot_match_source.get()("slot", "items", None) == ("items", False)
    assert slot_match_source.get() is None
    match_workers.release(first.store)
    assert not started[0].closed
    match_workers.prepare(first)
    with match_workers.active_match_workers(second):  # from an earlier Preview
        match_workers.release(first.store)
        assert not started[0].closed
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "4")
    with match_workers.active_match_workers(second) as playing:
        assert not playing
    monkeypatch.delenv("SQUASH_GEN2_SLOT_WORKERS")
    monkeypatch.setenv(match_workers.RNG_FLAG, "changed")
    with match_workers.active_match_workers(second):  # its children have another switch
        assert slot_match_source.get() is None
    match_workers.prepare(second)
    assert started[0].closed and len(started) == 2
    match_workers.release(second.store)
    assert started[1].closed and match_workers._WORKERS is None


def test_closing_a_store_never_loads_the_engine(tmp_path):
    code = ("import sys\nfrom beta_engine.experiment_gen2.l5store import L5Store\n"
            "L5Store(sys.argv[1], create=True).close()\n"
            "loaded = [name for name in sys.modules if name.startswith('beta_engine.infrastructure.db')"
            " or name.endswith('match_workers')]\nassert not loaded, loaded")
    subprocess.run([sys.executable, "-c", code, str(tmp_path / "store.sqlite")], check=True, timeout=60)


def test_a_child_never_loads_the_database_layer():
    """It would more than double the memory and the start of every child."""
    code = ("import pickle, sys\nfrom types import SimpleNamespace\n"
            "from beta_engine.experiment_gen2 import match_workers as m\n"
            "tasks = pickle.loads(sys.stdin.buffer.read())\n"
            "m.configured_writer(SimpleNamespace(serial_encoding_stats={}))\n"
            "m._packed(m.graph_codec(m.MatchResult), m._play(*tasks[0]))\n"
            "loaded = [name for name in sys.modules if name.startswith(('sqlalchemy', 'beta_engine.infrastructure.db'))]\n"
            "assert not loaded, loaded")
    subprocess.run([sys.executable, "-c", code], input=pickle.dumps(_tasks(1)), check=True, timeout=60)


@pytest.mark.parametrize("held, readers, expected", [
    (None, 4, 0), (500, 4, 4), (500, 3, 3), (500, 1, 0), (6500, 4, 0), (6400, 4, 2)])
def test_the_number_of_children_respects_memory_and_cores(monkeypatch, held, readers, expected):
    monkeypatch.setattr(match_workers, "held_mib", lambda: held)
    monkeypatch.setattr(match_workers, "reader_limit", lambda **_: readers)
    assert match_workers._count() == expected


@pytest.mark.parametrize("free, expected", [(700, 0), (768, 2), (1024, 4), (1700, 4)])
def test_children_start_beside_a_full_parent_of_a_long_career(monkeypatch, free, expected):
    """It holds 3.3 GiB, on a computer with 8 GiB only 1 to 2 GiB are free then."""
    monkeypatch.delenv("SQUASH_GEN2_MAX_READERS", raising=False)
    monkeypatch.setattr(inspection_budget, "_stalled", False)
    monkeypatch.setattr(inspection_budget, "_cpu_budget", lambda: 4)
    monkeypatch.setattr(inspection_budget, "_available", lambda: free * 1024 * 1024)
    monkeypatch.setattr(match_workers, "held_mib", lambda: 3300)
    assert match_workers._count() == expected


@pytest.fixture(scope="module")
def career(tmp_path_factory):
    """One migrated career with two playable slots of several matches."""
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _migrate

    return _migrate(tmp_path_factory.mktemp("matches"))


def _child(database, mode):
    proofs = mode if native is not None else "0"
    env = {name: value for name, value in os.environ.items() if not name.startswith(("SQUASH_GEN2_", "G2_"))}
    if mode != "replay":
        env |= {"SQUASH_GEN2_MATCH_WORKERS": mode, "SQUASH_GEN2_MAX_READERS": "4",
                "SQUASH_GEN2_TERMINAL_DIGEST_REUSE": proofs, "SQUASH_GEN2_CONTENT_GUARD": proofs,
                "SQUASH_GEN2_DRAW_PLAN_REUSE": mode}
        if proofs != "0":
            env["SQUASH_GEN2_CPP_CANONICAL"] = "on"
    result = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(database)],
                            capture_output=True, text=True, timeout=180, env=env)
    assert result.returncode == 0, (result.stderr, result.stdout)
    return json.loads(result.stdout.splitlines()[-1])


def test_saves_are_equal_and_an_ordinary_replay_accepts_them(career, tmp_path):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy

    proofs = []
    for mode in ("0", "1", "verify"):
        target = tmp_path / f"{mode}.sqlite"
        _copy(career, target)
        proof = _child(target, mode)
        assert proof.pop("played") == (proof["matches"] if mode != "0" else 0)
        assert _child(target, "replay") == proof["replayed"]  # a process without any switch
        proofs.append(proof)
    assert proofs[0] == proofs[1] == proofs[2] and proofs[0]["matches"] >= 4


def _main():
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _execute

    if match_workers.FLAG not in os.environ:
        with closing(L5Store(Path(sys.argv[1]), run_id="run")) as store:
            report = replay_audit(store, "run", "branch", from_anchor=False)
        assert match_workers._WORKERS is None
        print(json.dumps([report["head"], report["revisions"]]))
        return
    match_workers._count = lambda: 2  # also on a machine with little free memory
    played = matches = 0
    with closing(L5Store(Path(sys.argv[1]), run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            match_workers.prepare(rt)
            workers = match_workers._WORKERS
            assert (workers is None) == (os.environ[match_workers.FLAG] == "0")
            for index in range(2):
                if workers is not None:
                    _wait(workers)
                _execute(rt, f"step-{index}")
                accepted = rt.cp.events[-1].accepted
                matches += len(accepted)
                guard = rt._match_guard()
                assert guard is None or all(guard(match) for match in accepted)
            rt.save("both")
            proof = {"root": rt.head_root, "cp": rt.cp_fp, "tour": rt.tour_fingerprint, "matches": matches}
            played = workers.played if workers is not None else 0
            processes = [child.process for child in workers.children] if workers is not None else []
        report = replay_audit(store, "run", "branch", from_anchor=False)
        assert workers is None or workers.played == played
    assert not any(process.is_alive() for process in processes)
    print(json.dumps({**proof, "played": played, "replayed": [report["head"], report["revisions"]]}))


if __name__ == "__main__":
    _main()
