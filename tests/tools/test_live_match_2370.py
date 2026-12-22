"""Protocol tests. Process tests require the local native writer."""
import io
import json
import sys
import threading
import zlib
from types import SimpleNamespace

import pytest

from tools import live_match_2370 as live
from tools.bench_match_engine import build_cases
from tools.measure_live_2370 import eligible, slots


@pytest.fixture(scope="module")
def tasks():
    return tuple(live.pack(["run", "branch", "command", i], c.context, c.simulation_seed,
                           c.snapshot_hash, c.effective_match_health) for i, c in enumerate(build_cases(4)))


@pytest.fixture(scope="module")
def reply(tasks):
    return live.simulate(tasks[0])


def test_reply_identity(tasks, reply):
    assert live.validate(tasks[0], reply).model_dump_json().encode() == reply[32:]
    for wrong in (b"", reply[:-1], reply + b"x", reply[::-1]):
        with pytest.raises(ValueError):
            live.validate(tasks[0], wrong)
    for old in (b"run", b"branch", b"command"):
        with pytest.raises(ValueError):
            live.validate(tasks[0].replace(old, b"other", 1), reply)
    with pytest.raises(ValueError):
        live.validate(tasks[1], live.seal(tasks[1], reply[32:]))
    values = json.loads(tasks[0])
    values[2] += 1
    other = json.dumps(values).encode()
    with pytest.raises(ValueError, match="seed"):
        live.validate(other, live.seal(other, reply[32:]))


@pytest.mark.parametrize("key", ["rally_log", "stamina_log", "timeline_log", "sets_won", "match_id"])
def test_damaged_even_resealed(tasks, reply, key):
    value = json.loads(reply[32:])
    del value[key]
    with pytest.raises(ValueError):
        live.validate(tasks[0], live.seal(tasks[0], json.dumps(value, separators=(",", ":")).encode()))


def test_frame_limits_and_platform(monkeypatch):
    for frame in (b"", b"x", b"\x00\x00\x00\x03ab", b"\xff"*4):
        with pytest.raises((EOFError, ValueError)):
            live._read(io.BytesIO(frame), live.MAX_REPLY)
    for workers in (0, 1, 3, 5, True, 2.0):
        with pytest.raises(ValueError):
            live.Pool(workers)
    monkeypatch.setattr(sys, "platform", "unsupported")
    with pytest.raises(ValueError):
        live.Pool(2)


def test_gate(monkeypatch):
    rt = SimpleNamespace(_replay=False, head_id="h", run_id="r", branch_id="b", cp=None, _native_writer=True)
    slot = SimpleNamespace(run_id="r", branch_id="b", accepted=(), walkovers=(), remaining=range(4))
    rt._slot_encoding = SimpleNamespace(owner=rt, source=slot)
    observer = SimpleNamespace(__self__=rt._slot_encoding)
    command = SimpleNamespace(action="next-slot", expected_saved_head="h")
    monkeypatch.setattr(slots, "pending_group_walkovers", lambda *_: {})
    with slots.global_replay_projection_scope():
        assert eligible(rt, command, True, slot, observer)
        assert not eligible(rt, command, False, slot, observer)
        assert not eligible(rt, command, True, slot, None)
        for obj, attr, value in ((rt, "_replay", True), (rt, "head_id", "stale"), (rt, "branch_id", "other"),
                                 (command, "action", "next-match"), (slot, "accepted", ("partial",)),
                                 (slot, "walkovers", ("x",)), (slot, "remaining", range(129))):
            with monkeypatch.context() as change:
                change.setattr(obj, attr, value)
                assert not eligible(rt, command, True, slot, observer)
    with slots.global_replay_projection_scope(_reuse_simulated_matches=True):
        assert not eligible(rt, command, True, slot, observer)


@pytest.fixture
def native(monkeypatch):
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv("G2_CPP_CANONICAL", "on")



@pytest.mark.parametrize("stage", ["executor", "first-child", "second-child"])
def test_failed_pool_start_releases_budget_and_reaps_children(native, tasks, monkeypatch, stage):
    original_popen = live.subprocess.Popen
    started = []
    pool = live.Pool(2)

    def fail_executor(*args, **kwargs):
        raise OSError("injected startup failure")

    def fail_popen(*args, **kwargs):
        if len(started) == (0 if stage == "first-child" else 1):
            raise OSError("injected startup failure")
        child = original_popen(*args, **kwargs)
        started.append(child)
        return child

    with monkeypatch.context() as change:
        if stage == "executor":
            change.setattr(live, "ThreadPoolExecutor", fail_executor)
        else:
            change.setattr(live.subprocess, "Popen", fail_popen)
        # The injected exception occurs in __enter__, so __exit__ cannot
        # rescue the budget or any already-started worker.
        with pytest.raises(OSError, match="injected startup failure"), pool:
            pytest.fail("Pool unexpectedly entered")
    assert len(started) == (1 if stage == "second-child" else 0)
    assert not pool.children
    assert all(c.poll() is not None and c.stdin.closed and c.stdout.closed for c in started)
    # Exercise the actual next pool, not just the lock implementation.
    with live.Pool(2) as retry:
        assert [r.model_dump_json().encode() for r in retry.ordered(tasks[:2])] == [
            live.simulate(t)[32:] for t in tasks[:2]
        ]


def test_failed_pool_start_releases_budget_even_if_cleanup_raises(monkeypatch):
    # No real worker is created in this artificial cleanup-failure case.
    def fail_executor(*args, **kwargs):
        raise OSError("injected startup failure")

    def fail_cleanup():
        raise RuntimeError("injected cleanup failure")

    pool = live.Pool(2)
    with monkeypatch.context() as change:
        change.setattr(live, "ThreadPoolExecutor", fail_executor)
        change.setattr(pool, "close", fail_cleanup)
        with pytest.raises(RuntimeError, match="injected cleanup failure") as error, pool:
            pytest.fail("Pool unexpectedly entered")
    assert isinstance(error.value.__context__, OSError)
    assert live._LIMIT.acquire(blocking=False)
    live._LIMIT.release()


def test_reverse_finish_and_isolation(native, tasks, monkeypatch):
    original = live._exchange
    later = threading.Event()

    def reverse(child, request):
        if request == tasks[0]:
            assert later.wait(10)
        value = original(child, request)
        if request == tasks[1]:
            later.set()
        return value

    monkeypatch.setattr(live, "_exchange", reverse)
    with live.Pool(2) as pool:
        with pytest.raises(RuntimeError), live.Pool(2):
            pass
        results = pool.ordered(tasks)
        first = next(results)
        with pytest.raises(RuntimeError):
            next(pool.ordered(tasks))
        outputs = [first, *results]
        assert len({c.pid for c in pool.children}) == 2 and pool.matches == 4
        assert [r.model_dump_json().encode() for r in outputs] == [live.simulate(t)[32:] for t in tasks]
        first.sets.clear()
        again = list(pool.ordered(tasks))
        assert again[0].sets


@pytest.mark.parametrize("failure", ["duplicate", "missing", "exit", "cancel", "exception"])
def test_abandon_batch(native, tasks, failure, monkeypatch):
    original = live._exchange

    def corrupt(child, request):
        if request == tasks[1]:
            if failure == "duplicate":
                return original(child, tasks[0])
            if failure == "missing":
                return b""
            if failure == "exit":
                child.kill()
                child.wait(5)
            if failure == "exception":
                raise RuntimeError("injected")
        return original(child, request)

    monkeypatch.setattr(live, "_exchange", corrupt)
    with live.Pool(2) as pool:
        children = pool.children.copy()
        iterator = pool.ordered(tasks)
        next(iterator)
        if failure == "cancel":
            iterator.close()
        else:
            with pytest.raises((EOFError, ValueError, OSError, RuntimeError)):
                next(iterator)
        assert not pool.children and all(c.poll() is not None for c in children)



def test_zlib_reply_roundtrip_keeps_existing_validation(tasks, reply):
    encoded = live._encode_compressed_reply(reply)
    assert live._decode_compressed_reply(encoded) == reply
    assert live.validate(tasks[0], live._decode_compressed_reply(encoded)).model_dump_json().encode() == reply[32:]
    with pytest.raises(ValueError):
        live.validate(tasks[1], live._decode_compressed_reply(encoded))
    corrupted = live._encode_compressed_reply(reply[:-1])
    with pytest.raises(ValueError):
        live.validate(tasks[0], live._decode_compressed_reply(corrupted))


def test_zlib_frame_rejects_bad_streams_and_decoded_overflow():
    valid = zlib.compress(b"x" * live.MAX_REPLY, level=1)
    assert len(live._decode_compressed_reply(valid)) == live.MAX_REPLY
    invalid = (
        b"", b"not zlib", valid[:-1], valid + b"trailing",
        valid + zlib.compress(b"second"),
        zlib.compress(b"", level=1),
        zlib.compress(b"x" * (live.MAX_REPLY + 1), level=1),
        b"x" * (live.MAX_WIRE_REPLY + 1),
    )
    for encoded in invalid:
        with pytest.raises(ValueError):
            live._decode_compressed_reply(encoded)
    for payload in (b"", b"x" * (live.MAX_REPLY + 1)):
        with pytest.raises(ValueError):
            live._encode_compressed_reply(payload)
    with pytest.raises(ValueError):
        live.Pool(2, reply_codec="unknown")


def test_real_compressed_workers_are_byte_exact_and_count_wire_bytes(native, tasks):
    with live.Pool(2, reply_codec="zlib1") as pool:
        result = list(pool.ordered(tasks))
        assert pool.matches == len(tasks)
        expected = [live.simulate(t) for t in tasks]
        assert [r.model_dump_json().encode() for r in result] == [r[32:] for r in expected]
        assert pool.decoded_received == sum(len(r) + 4 for r in expected)
        assert 0 < pool.received < pool.decoded_received
        assert pool.sent == sum(len(t) + 4 for t in tasks)


def test_compressed_exchange_failure_reaps_workers(native, tasks, monkeypatch):
    original = live._exchange_compressed

    def fail(child, request):
        if request == tasks[1]:
            return live._decode_compressed_reply(b"invalid"), 7
        return original(child, request)

    monkeypatch.setattr(live, "_exchange_compressed", fail)
    with live.Pool(2, reply_codec="zlib1") as pool:
        children = pool.children.copy()
        results = pool.ordered(tasks)
        next(results)
        with pytest.raises(ValueError, match="compressed"):
            next(results)
        assert not pool.children
        assert all(c.poll() is not None for c in children)


def test_counterbalanced_identity():
    from tools.early_2370 import compare

    rows = [{"head": "same", "digest": "raw", "reference": "saved", "metrics": {"mode": n}}
            for n in (1, 4, 4, 1)]
    assert "missing_hardware" in compare(rows)["flags"]
    with pytest.raises(ValueError):
        compare(rows[:-1])
    for key in ("head", "digest", "reference"):
        with pytest.raises(ValueError):
            compare([*rows[:-1], {**rows[-1], key: "different"}])
