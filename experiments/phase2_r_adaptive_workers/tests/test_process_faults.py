"""Spawn/pipe evidence on real MatchEngine tasks. No career or store is opened."""

import os
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from beta_engine.experiment_gen2 import match_workers as mw
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from experiments.phase2_r_adaptive_workers import faults, guard
from tools.bench_match_engine import build_cases


@pytest.fixture(scope="module")
def cases():
    # Keep both ends on the Python path, whatever the shell normally launches.
    with patch.dict(
        os.environ,
        {
            "SQUASH_GEN2_NATIVE": "0",
            mw.RNG_FLAG: "0",
            "SQUASH_GEN2_CPP_CANONICAL": "off",
            "G2_CPP_CANONICAL": "off",
        },
    ):
        tasks = [
            (c.context, c.simulation_seed, c.snapshot_hash, c.effective_match_health)
            for c in build_cases(4)
        ]
        yield tasks, [mw._play(*task) for task in tasks]


def _ready(pool):
    for child in tuple(pool.children):
        assert child.ready or child.connection.poll(mw.MATCH_SECONDS)
    pool._greet()


@contextmanager
def _pool(fault, *, second=False):
    # A single child models a surviving helper, never an admission proposal.
    if mw._count() < 2 or mw.other_helpers():
        pytest.skip("Stock budget disallows starting helpers here")
    gate = faults.Gate.create()
    workers = faults.GuardedWorkers(0, guard.settings())
    owned = []
    try:
        workers.children.append(faults.injected_child(fault, gate))
        owned.append(workers.children[0].process)
        if second:
            workers.children.append(mw._Child())
            owned.append(workers.children[1].process)
        if fault != "held-greeting":
            _ready(workers)
        yield workers, gate
    finally:
        try:
            workers.close()
        finally:
            gate.resume()
            leaked = []
            for process in owned:
                if process.is_alive():
                    leaked.append(process.pid)
                    mw.end_process(process)
                if not process.is_alive():
                    process.close()
            assert not leaked, "Pool cleanup left a child behind"


def _slot(tasks):
    items = tuple(
        SimpleNamespace(seed=t[1], health=t[3], index=i) for i, t in enumerate(tasks)
    )
    slot = SimpleNamespace(remaining=items)
    calls = []

    def prepare(current, item):
        assert current is slot
        calls.append(item.index)
        task = tasks[item.index]
        return task[0], item.index, task[2]

    return slot, prepare, calls


def _ordered(rows):
    by_index = sorted(rows, key=lambda row: row[0])
    for n, (index, (_, original, _), _) in enumerate(by_index):
        assert index == original == n
    return [result for _, _, result in by_index]


def _equal(actual, expected):
    assert actual == expected
    assert [r.model_dump_json() for r in actual] == [
        r.model_dump_json() for r in expected
    ]
    assert all(
        r.rally_log.events and r.timeline_log.events and r.stamina_log.transitions
        for r in actual
    )


def test_late_greeting_never_blocks_parent_then_worker_really_answers(cases):
    tasks, expected = cases
    with _pool("held-greeting") as (pool, gate):
        gate.wait()
        _equal(pool.results(tasks[:1]), expected[:1])
        assert pool.played == 0
        gate.resume()
        _ready(pool)
        _equal(pool.results(tasks[1:2], verify=True), expected[1:2])
        assert pool.played == 1


def test_bad_greeting_cannot_accept_work(cases):
    tasks, _ = cases
    with _pool("bad-greeting") as (pool, _):
        assert not pool.children and pool.results(tasks) is None and pool.played == 0


@pytest.mark.parametrize("fault", ("dead", "closed", "damaged"))
def test_transport_failure_replays_locally_in_order(cases, fault):
    tasks, expected = cases
    with _pool(fault) as (pool, _):
        child = pool.children[0]
        if fault == "dead":
            assert mw.end_process(child.process)
        if fault == "closed":
            child.connection.close()
        _equal(pool.results(tasks[:2], verify=True), expected[:2])
        assert not pool.children and pool.played == 0


@pytest.mark.parametrize("fault", ("held-task", "held-answer"))
def test_loss_after_receipt_or_reply_past_deadline(cases, fault):
    tasks, expected = cases
    slot, prepare, calls = _slot(tasks[:1])
    with _pool(fault) as (pool, gate):
        pool.begin(slot, slot.remaining, prepare)
        gate.wait()
        child = pool.children[0]
        assert len(child.queue) == 1
        if fault == "held-task":
            assert mw.end_process(child.process)
        else:
            # Backdate the dispatch after _run resets Preview clocks. Leave
            # MATCH_SECONDS, poll cadence and every production timeout intact.
            answering = pool._answering

            def late():
                child.since -= mw.MATCH_SECONDS + 1
                gate.resume()
                assert child.connection.poll(mw.MATCH_SECONDS)
                return answering()

            pool._answering = late
        _equal(
            _ordered(pool.play(slot, slot.remaining, prepare, verify=True)),
            expected[:1],
        )
        assert calls == [0] and pool.played == 0 and not pool.children


@pytest.mark.parametrize(
    "fault, verify, message",
    [
        ("bad-fingerprint", True, "another match"),
        ("bad-fingerprint", False, "fingerprint differs"),
        ("bad-tag", False, "encoding"),
        ("wrong-type", False, "something else"),
        ("duplicate", False, "task or logs"),
    ],
)
def test_well_transported_invalid_answer_aborts_the_batch(
    cases, fault, verify, message
):
    tasks, _ = cases
    with _pool(fault) as (pool, _):
        with pytest.raises(G2IntegrityError, match=message):
            pool.results(tasks[:2], verify=verify)
        assert not pool.children
        assert pool.played == (1 if fault == "duplicate" else 0)


def test_controlled_out_of_order_then_close_during_execution(cases):
    tasks, expected = cases
    slot, prepare, calls = _slot(tasks)
    with _pool("held-answer", second=True) as (pool, gate):
        pool.begin(slot, slot.remaining, prepare)
        gate.wait()
        assert [len(c.queue) for c in pool.children] == [mw.QUEUE, mw.QUEUE]
        rows = pool.play(slot, slot.remaining, prepare, verify=True)
        first = next(rows)
        assert first[0] == 1 and pool.played == 1
        pool.close()  # worker zero still has its calculated answer at the gate
        _equal(_ordered([first, *rows]), expected)
        assert calls == list(range(len(tasks))) and pool.played == 1


def test_abandoned_preview_and_repeated_execute_do_not_reuse_stale_replies(cases):
    tasks, expected = cases
    old, stale, _ = _slot(tasks[:2])
    slot, prepare, calls = _slot(tasks[2:])
    with _pool("held-answer") as (pool, gate):
        pool.begin(old, old.remaining, stale)
        gate.wait()
        pool.begin(slot, slot.remaining, prepare)
        assert len(pool.children[0].queue) == mw.QUEUE
        gate.resume()
        for attempt in (1, 2):
            _equal(
                _ordered(pool.play(slot, slot.remaining, prepare, verify=True)),
                expected[2:],
            )
            assert pool.played == 2 * attempt and calls == [0, 1] * attempt


def test_partial_pool_spawn_failure_reaps_started_child(cases, monkeypatch):
    if mw._count() < 2 or mw.other_helpers():
        pytest.skip("Stock budget disallows starting helpers here")
    started = []
    original = mw._Child

    def spawn():
        if started:
            raise OSError("injected partial spawn failure")
        child = original()
        started.append(child.process)
        return child

    monkeypatch.setattr(mw, "_Child", spawn)
    try:
        with pytest.raises(OSError, match="partial spawn"):
            mw.MatchWorkers(2, mw._settings())
        assert len(started) == 1 and not started[0].is_alive()
    finally:
        for process in started:
            if process.is_alive():
                mw.end_process(process)
            process.close()
