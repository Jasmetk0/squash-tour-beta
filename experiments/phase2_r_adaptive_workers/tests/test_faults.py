"""Deterministic R4 boundary tests. No subprocess, network or career I/O."""

import os
import pickle
from collections import deque
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from beta_engine.domain.tournaments.calendar_global_slots import slot_match_source
from beta_engine.experiment_gen2 import match_workers as mw
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from experiments.phase2_r_adaptive_workers import faults, guard
from tools.bench_match_engine import build_cases


@pytest.fixture(scope="module")
def answered():
    with patch.dict(
        os.environ,
        {
            "SQUASH_GEN2_NATIVE": "0",
            mw.RNG_FLAG: "0",
            "SQUASH_GEN2_CPP_CANONICAL": "off",
            "G2_CPP_CANONICAL": "off",
        },
    ):
        case = build_cases(1)[0]
        task = (
            case.context,
            case.simulation_seed,
            case.snapshot_hash,
            case.effective_match_health,
        )
        result = mw._play(*task)
        yield task, result, mw._packed(None, result)


@pytest.mark.parametrize(
    "reply",
    [
        None,
        b"",
        bytearray(40),
        b"x" * 33,
        b"x" * 32 + b"gdata",
        b"x" * 32 + b"px",
        b"x" * 32 + b"?" + pickle.dumps(None, pickle.HIGHEST_PROTOCOL),
        b"x" * 32 + b"p" + pickle.dumps(None, pickle.HIGHEST_PROTOCOL)[:-1],
    ],
)
def test_bad_envelope_never_reaches_decoder(monkeypatch, answered, reply):
    task, _, _ = answered
    pool = faults.GuardedWorkers(0, guard.settings())
    monkeypatch.setattr(
        mw.MatchWorkers, "_result", lambda *args: pytest.fail("Decoded malformed frame")
    )
    with pytest.raises(G2IntegrityError):
        pool._result(task, reply, False, None, [])
    assert pool.played == 0


@pytest.mark.parametrize(
    "field",
    ["rally_log", "timeline_log", "stamina_log", "player_a_id", "match_id", "best_of"],
)
def test_checksum_valid_wrong_identity_or_missing_log_is_rejected(answered, field):
    task, result, _ = answered
    changed = result.model_copy(
        update={
            field: None if field.endswith("_log") else 17 if field == "best_of" else "x"
        }
    )
    reply = mw._packed(None, changed)
    pool = faults.GuardedWorkers(0, guard.settings())
    with pytest.raises(G2IntegrityError, match="task or logs"):
        pool._result(task, reply, False, None, [])
    assert pool.played == 0


def test_rehashed_truncated_rallies_and_wrong_anchor_rejected(answered):
    task, result, reply = answered
    truncated = result.rally_log.model_copy(
        update={"events": result.rally_log.events[:-1]}
    )
    changed = result.model_copy(update={"rally_log": truncated})
    with pytest.raises(G2IntegrityError, match="task or logs"):
        guard.check_result(task, mw._packed(None, changed), changed)
    with pytest.raises(G2IntegrityError, match="task or logs"):
        guard.check_result((*task[:2], "0" * 64, task[3]), reply, result)


def test_recompute_bypasses_and_restores_played_fingerprint_cache(answered):
    task, result, reply = answered
    altered = bytes([reply[0] ^ 1]) + reply[1:]
    known = {id(result): (result, altered[:32].hex())}
    token = mw.played_fingerprints.set(known)
    try:
        with pytest.raises(G2IntegrityError, match="fingerprint"):
            guard.check_result(task, altered, result)
        assert mw.played_fingerprints.get() is known
        assert guard.check_result(task, reply, result) is result
    finally:
        mw.played_fingerprints.reset(token)


def test_verify_replays_even_when_every_identity_and_digest_matches(answered):
    task, result, reply = answered
    other_seed = task[0], task[1] + 1, *task[2:]
    pool = faults.GuardedWorkers(0, guard.settings())
    with pytest.raises(G2IntegrityError, match="another match"):
        pool._result(other_seed, reply, True, None, [])
    assert pool.played == 0
    assert pool._result(task, reply, True, None, []) == result
    assert pool.played == 1


def test_timeout_exact_boundary_is_unchanged(monkeypatch):
    child = object.__new__(mw._Child)
    child.since, child.queue = 10.0, deque([("turn", 1)])
    assert mw.MATCH_SECONDS == 60.0
    monkeypatch.setattr(mw, "time", SimpleNamespace(monotonic=lambda: 70.0))
    assert not child.late()
    child.since -= 0.001
    assert child.late()
    child.queue.clear()
    assert not child.late()


def test_unserializable_task_aborts_without_local_retry(monkeypatch, answered):
    task, _, _ = answered
    child = object.__new__(mw._Child)
    stopped = []
    child.ready, child.queue = True, deque()
    child.stop = lambda: stopped.append(child)
    child.connection = SimpleNamespace(
        send_bytes=lambda _: pytest.fail("Sent malformed task")
    )
    pool = faults.GuardedWorkers(0, guard.settings())
    pool.children = [child]
    monkeypatch.setattr(mw, "_play", lambda *_: pytest.fail("Retried malformed task"))
    with pytest.raises((AttributeError, pickle.PicklingError)):
        pool.results([(*task, lambda: None)])
    assert not pool.children and stopped == [child] and pool.played == 0


def test_inaccessible_preview_inputs_are_required_again_on_execute():
    attempts = []

    def prepare(*_):
        attempts.append(True)
        raise G2IntegrityError("Frozen task is unavailable")

    pool = faults.GuardedWorkers(0, guard.settings())
    pool.children = [object()]
    slot, items = object(), (object(),)
    with pytest.raises(G2IntegrityError, match="unavailable"):
        pool.begin(slot, items, prepare)
    assert pool._begun is None
    with pytest.raises(G2IntegrityError, match="unavailable"):
        pool.play(slot, items, prepare)
    assert len(attempts) == 2 and pool.played == 0


class _Store:
    pass


def _runtime(replay=False):
    return SimpleNamespace(store=_Store(), _replay=replay, _field_sets=None, world=None)


@pytest.fixture
def isolated(monkeypatch):
    monkeypatch.setattr(mw, "_WORKERS", None)
    monkeypatch.setattr(mw, "_OWNER", None)
    monkeypatch.setattr(mw, "_settings", guard.settings)
    monkeypatch.setenv(mw.FLAG, "verify")
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "1")
    monkeypatch.setattr(mw, "other_helpers", lambda: [])
    monkeypatch.setattr(mw, "held_mib", lambda: 1024)
    monkeypatch.setattr(mw, "reader_limit", lambda **_: 2)
    yield
    mw._release_all()


@pytest.mark.parametrize(
    "key",
    [
        "G2_CPP_CANONICAL",
        "SQUASH_GEN2_CPP_CANONICAL",
        "SQUASH_GEN2_NATIVE",
        mw.RNG_FLAG,
    ],
)
def test_changed_switch_excludes_then_replaces_pool_and_store_owns_release(
    monkeypatch, isolated, key
):
    started = []

    class Stub:
        def __init__(self, count, settings):
            self.settings, self.children = settings, [None] * count
            started.append(self)

        def close(self):
            self.children.clear()

    monkeypatch.setattr(mw, "MatchWorkers", Stub)
    monkeypatch.delenv(key, raising=False)
    first, second, replay = _runtime(), _runtime(), _runtime(True)
    mw.prepare(replay)
    assert not started
    mw.prepare(first)
    mw.prepare(second)
    mw.release(first.store)
    assert len(started) == 1 and started[0].children
    with mw.active_match_workers(replay) as active:
        assert not active and slot_match_source.get() is None
    monkeypatch.setenv(key, "1" if key in {mw.RNG_FLAG, "SQUASH_GEN2_NATIVE"} else "on")
    with mw.active_match_workers(second) as active:
        assert not active and slot_match_source.get() is None
    mw.prepare(second)
    assert len(started) == 2 and not started[0].children
    with (
        pytest.raises(RuntimeError, match="abort"),
        mw.active_match_workers(second) as active,
    ):
        assert active and slot_match_source.get() is not None
        raise RuntimeError("abort")
    assert slot_match_source.get() is None and mw.played_fingerprints.get() is None
    mw.release(second.store)
    assert not started[1].children and mw._WORKERS is None
    reopened = _runtime()
    mw.prepare(reopened)
    mw.release(reopened.store)
    assert len(started) == 3 and not started[-1].children


@pytest.mark.parametrize(
    "held, readers, count",
    [
        (None, 4, 0),
        (6656, 4, 0),
        (6464, 4, 0),
        (6272, 4, 2),
        (1024, 1, 0),
        (1024, 2, 2),
    ],
)
def test_stock_budget_rejects_unknown_zero_and_one_helpers(
    monkeypatch, isolated, held, readers, count
):
    monkeypatch.setattr(mw, "held_mib", lambda: held)
    monkeypatch.setattr(mw, "reader_limit", lambda **_: readers)
    assert mw._count() == count


def test_other_helpers_and_slot_workers_exclude_start_and_spawn_error_stays_serial(
    monkeypatch, isolated
):
    attempts = []

    def refused():
        attempts.append(True)
        raise OSError("injected spawn failure")

    rt = _runtime()
    monkeypatch.setattr(mw, "_Child", refused)
    monkeypatch.setattr(mw, "other_helpers", lambda: [object()])
    mw.prepare(rt)
    monkeypatch.setattr(mw, "other_helpers", lambda: [])
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "2")
    mw.prepare(rt)
    assert not attempts
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "1")
    mw.prepare(rt)
    assert attempts == [True] and mw._WORKERS is None
    with mw.active_match_workers(rt) as active:
        assert not active and slot_match_source.get() is None
