"""EXPERIMENT — DO NOT MERGE. Return transport on an actual HTTP/SQLite slot."""

import json
import os
import time
import weakref
from concurrent.futures import Future
from contextlib import closing
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy import text

from beta_engine.application.calendar_global_slot_service import prepare_global_slot
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand,
    CalendarTourService,
)
from beta_engine.domain.tournaments.calendar_global_slots import (
    accept_slot,
    calculate_match,
)
from beta_engine.experiment_gen2.parallel_slots import MAX_RESTARTS, SlotPool
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]


@pytest.fixture(scope="module")
def source(tmp_path_factory):
    path = tmp_path_factory.mktemp("slot-returns") / "source.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        repo = ready(server)
        cmd = CalendarTourCommand.model_validate(command(inspect(server), "next-slot"))
        with repo._session_factory() as session:
            session.execute(text("BEGIN"))
            ctx, state, signed = CalendarTourService(repo)._context(session, "run", "branch")
            slot, _ = prepare_global_slot(session, ctx, state, cmd, signed=signed)
    assert len(slot.remaining) == 4
    expected = {s.match_id: calculate_match(slot, s).model_dump_json() for s in slot.remaining}
    return ctx[4], slot, expected


@pytest.fixture(autouse=True)
def config(monkeypatch):
    monkeypatch.setenv("G2_PARALLEL_INPUT", "compact")
    monkeypatch.setenv("G2_PARALLEL_TRANSFER", "json")
    monkeypatch.setenv("G2_PARALLEL_DECODE", "ready")
    monkeypatch.delenv("G2_PARALLEL_CRASH_ONCE", raising=False)
    monkeypatch.delenv("G2_PARALLEL_CHECK", raising=False)


def test_decode_is_opt_in_and_json_only(monkeypatch):
    monkeypatch.delenv("G2_PARALLEL_DECODE")
    assert not SlotPool(2).decode_ready
    for mode, transfer in (("fast", "json"), ("ready", "pickle")):
        monkeypatch.setenv("G2_PARALLEL_DECODE", mode)
        monkeypatch.setenv("G2_PARALLEL_TRANSFER", transfer)
        with pytest.raises(ValueError, match="G2_PARALLEL_DECODE"):
            SlotPool(2)


class Replies(SlotPool):
    """Fault boundary only. Return known bytes to the actual collector."""

    def __init__(self, expected, mutate):
        super().__init__(2)
        self.expected, self.mutate = expected, mutate

    def _pool(self):
        return SimpleNamespace(submit=self.submit)

    def submit(self, fn, wire, ids, *args, **kwargs):
        pairs = [(mid, self.expected[mid]) for mid in ids]
        if ids[0] == next(iter(self.expected)):
            self.mutate(pairs)
        future = Future()
        future.set_result(pairs)
        return future


@pytest.mark.parametrize("damage", ["duplicate", "missing", "foreign", "swapped", "invalid", "no-log"])
def test_corrupt_batch_never_reaches_accept_or_fallback(source, damage):
    checkpoint, slot, expected = source

    def corrupt(pairs):
        mid, data = pairs[0]
        if damage == "duplicate":
            pairs[0] = pairs[1]
        elif damage == "missing":
            pairs.pop()
        elif damage == "foreign":
            pairs[0] = ("foreign", data)
        elif damage == "swapped":
            pairs[0] = (mid, pairs[1][1])
        elif damage == "invalid":
            pairs[0] = (mid, data[:-1])
        else:
            body = json.loads(data)
            body["result"]["rally_log"] = None
            pairs[0] = (mid, json.dumps(body))

    p = Replies(expected, corrupt)
    with pytest.raises(ValidationError if damage in {"invalid", "no-log"} else ValueError):
        p.accept_slot(checkpoint, slot)
    assert p.stats["slots"] == p.stats["parent_fallback"] == p.stats["restarts"] == 0
    assert p.stats["transfer_bytes"] == p.stats["input_transfer_bytes"] > 0
    p.mutate = lambda _: None
    assert p.accept_slot(checkpoint, slot)[1] == accept_slot(checkpoint, slot)[1]


def test_last_submitted_first_completed_releases_future_and_keeps_order(source):
    _, slot, expected = source
    ids = list(expected)
    seen = []

    class Reversed(SlotPool):
        def _pool(self):
            return SimpleNamespace(submit=self.submit)

        def submit(self, fn, wire, chunk, *args, **kwargs):
            future = Future()
            if chunk[0] == ids[0]:
                self.first = future
            else:
                future.set_result([(mid, expected[mid]) for mid in chunk])
                self.early = weakref.ref(future)
            return future

        def _decode_chunk(self, chunk, pairs):
            seen.append(chunk)
            if chunk[0] == ids[1]:
                self.first.set_result([(mid, expected[mid]) for mid in ids[::2]])
            else:
                assert self.early() is None
            return super()._decode_chunk(chunk, pairs)

    p = Reversed(2)
    result = p.compute(slot, slot.remaining, calculate_match)
    assert seen == [ids[1::2], ids[::2]]
    assert list(result) == ids[::2] + ids[1::2]
    assert {mid: m.model_dump_json() for mid, m in result.items()} == expected
    with pytest.raises(ValueError, match="Duplicate requested"):
        p.compute(slot, slot.remaining * 2, calculate_match)


def test_whole_slot_observer_gets_original_wire_and_raw_order_before_validation(source):
    _, slot, expected = source
    ids = list(expected)
    calls = []

    def observe(source_slot, items, wire, chunks, texts):
        assert source_slot is slot and tuple(items) == slot.remaining
        assert wire == p._slot_json(slot, items)
        assert chunks == [ids[::2], ids[1::2]]
        assert texts == expected and list(texts) == ids[::2] + ids[1::2]
        calls.append(True)
        texts[ids[0]] = "{"  # D validates the callback's actual output.

    p = Replies(expected, lambda _: None)
    p.observer = observe
    with pytest.raises(ValidationError):
        p.compute(slot, slot.remaining, calculate_match)
    assert calls == [True] and p.stats["slots"] == 0


def _crash_after_first_decode(signal):
    deadline = time.monotonic() + 30
    while not signal.exists():
        if time.monotonic() > deadline:
            raise TimeoutError("First chunk was not consumed")
        time.sleep(0.01)
    os._exit(17)


@pytest.mark.parametrize("exhaust", [False, True])
def test_real_worker_loss_after_success_partial_slot_retry_and_fallback(source, tmp_path, monkeypatch, exhaust):
    checkpoint, slot, expected = source
    monkeypatch.setenv("G2_PARALLEL_CHECK", "1")
    signal = tmp_path / "decoded"
    cp, partial = accept_slot(checkpoint, slot, match_id=slot.remaining[0].match_id)
    first, second = [list(partial.remaining[i::2]) for i in range(2)]
    calls, fallbacks = [], []

    class FailAfterSuccess(SlotPool):
        def _pool(self):
            executor = super()._pool()

            def submit(fn, wire, ids, *args, **kwargs):
                calls.append(ids)
                if ids[0] == second[0].match_id and (exhaust or not self.stats["restarts"]):
                    return executor.submit(_crash_after_first_decode, signal)
                return executor.submit(fn, wire, ids, *args, **kwargs)

            return SimpleNamespace(submit=submit)

        def _decode_chunk(self, chunk, pairs):
            result = super()._decode_chunk(chunk, pairs)
            signal.touch()
            return result

        def compute(self, slot, items, sequential):
            def fallback(s, item):
                fallbacks.append(item.match_id)
                return sequential(s, item)

            return super().compute(slot, items, fallback)

        def _check(self, slot, items, results, sequential):
            return super()._check(slot, items, results, calculate_match)

    with closing(FailAfterSuccess(2)) as p:
        successor, complete = p.accept_slot(cp, partial)
        assert successor == accept_slot(checkpoint, slot)[0]
        assert [m.match_id for m in complete.accepted] == sorted(expected)
        assert {m.match_id: m.model_dump_json() for m in complete.accepted} == expected
        assert signal.exists() and p.stats["checked"] == p.stats["matches"] == 3
        assert p.stats["slots"] == 1
        assert p.stats["restarts"] == (MAX_RESTARTS + 1 if exhaust else 1)
        assert calls == [[s.match_id for s in first]] + [[second[0].match_id]] * (MAX_RESTARTS + 1 if exhaust else 2)
        assert fallbacks == ([second[0].match_id] if exhaust else [])
        assert p.stats["parent_fallback"] == len(fallbacks)
        sent = len(p._slot_json(partial, partial.remaining).encode()) * (1 if exhaust else 2)
        replies = sum(len(expected[s.match_id].encode()) for s in partial.remaining if s.match_id not in fallbacks)
        assert p.stats["input_transfer_bytes"] == sent
        assert p.stats["transfer_bytes"] == sent + replies
