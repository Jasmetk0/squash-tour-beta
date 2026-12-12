"""Compare both experimental transports on a real frozen multi-edition slot."""

import hashlib
import json
import multiprocessing
import uuid
from contextlib import ExitStack
from itertools import count
from statistics import median
from time import perf_counter

import pytest
from sqlalchemy import text

from beta_engine.api import deps
from beta_engine.application import calendar_global_slot_service
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand,
    CalendarTourService,
)
from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
from beta_engine.experiment_gen2.parallel_slots import SlotPool, SlotWorkerInput, _work
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]


def _prepare_slot(session, context, state, request, signed):
    freeze_slot = calendar_global_slot_service.freeze_slot
    freeze_samples = []

    def timed_freeze(*args, **kwargs):
        started = perf_counter()
        slot = freeze_slot(*args, **kwargs)
        freeze_samples.append(1000 * (perf_counter() - started))
        return slot

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(calendar_global_slot_service, "freeze_slot", timed_freeze)
        started = perf_counter()
        slot, preview = calendar_global_slot_service.prepare_global_slot(
            session, context, state, request, signed=signed,
        )
        prepare_ms = 1000 * (perf_counter() - started)
    assert len(freeze_samples) == 1
    assert slot.snapshot_fingerprint == preview["snapshot_fingerprint"]
    assert {item.match_id for item in slot.remaining} == set(preview["selected_match_ids"])
    return slot, {"freeze_ms": round(freeze_samples[0], 2), "prepare_ms": round(prepare_ms, 2)}


@pytest.fixture(
    scope="module",
    params=[(8, ("parallel-a", "parallel-b")), (32, tuple(f"parallel-{i}" for i in range(8)))],
    ids=["small", "dense"],
)
def frozen_slot(tmp_path_factory, request):
    population, edition_ids = request.param
    database = tmp_path_factory.mktemp("gen2-worker-input") / "slot.sqlite"
    sequence = count()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(deps, "uuid4", lambda: uuid.uuid5(uuid.NAMESPACE_URL, f"worker-ab:{population}:{next(sequence)}"))
        with ApiServer(database_url=f"sqlite:///{database}") as server:
            repository = ready(server, population=population, edition_ids=edition_ids)
            next_slot = CalendarTourCommand.model_validate(command(inspect(server), "next-slot"))
            with repository._session_factory() as session:
                session.execute(text("BEGIN"))
                context, state, signed = CalendarTourService(repository)._context(session, "run", "branch")
                slot, parent = _prepare_slot(session, context, state, next_slot, signed)

    assert len(slot.players) == population
    assert len(slot.authorities) == len(edition_ids)
    assert all(authority.ranking_authority is not None for authority in slot.authorities)
    assert len(slot.remaining) == 2 * len(edition_ids)
    return slot, parent


def test_compact_slot_worker_preserves_every_match_byte(frozen_slot, monkeypatch):
    slot, _ = frozen_slot
    items = slot.remaining
    match_ids = [item.match_id for item in items]

    monkeypatch.setenv("G2_PARALLEL_INPUT", "full")
    full = SlotPool(2)._slot_json(slot, items)
    monkeypatch.setenv("G2_PARALLEL_INPUT", "compact")
    compact = SlotPool(2)._slot_json(slot, items)
    assert len(compact.encode("utf-8")) < len(full.encode("utf-8"))
    assert SlotWorkerInput.model_validate_json(compact).snapshot_fingerprint == slot.snapshot_fingerprint
    assert _work(compact, match_ids, compact=True) == _work(full, match_ids)


def _run_pool(pool, slot, expected):
    input_before = pool.stats["input_transfer_bytes"]
    started = perf_counter()
    matches = pool.compute(slot, slot.remaining, calculate_match)
    elapsed = perf_counter() - started
    assert {match_id: match.model_dump_json() for match_id, match in matches.items()} == expected
    assert pool.stats["restarts"] == 0
    assert pool.stats["parent_fallback"] == 0
    return {
        "input_bytes": pool.stats["input_transfer_bytes"] - input_before,
        "wall_ms": round(1000 * elapsed, 2),
    }


@pytest.mark.skipif("forkserver" not in multiprocessing.get_all_start_methods(), reason="worker pool uses forkserver")
def test_both_real_worker_pools_produce_the_exact_same_matches(frozen_slot, monkeypatch, capfd):
    slot, parent = frozen_slot
    expected = {item.match_id: calculate_match(slot, item).model_dump_json() for item in slot.remaining}
    monkeypatch.setenv("G2_PARALLEL_TRANSFER", "json")
    monkeypatch.setenv("G2_PARALLEL_CHECK", "0")
    monkeypatch.delenv("G2_PARALLEL_CRASH_ONCE", raising=False)
    pools = {}
    samples = {"full": [], "compact": []}
    with ExitStack() as cleanup:
        for mode in samples:
            monkeypatch.setenv("G2_PARALLEL_INPUT", mode)
            pool = pools[mode] = SlotPool(2)
            cleanup.callback(pool.close)
            _run_pool(pool, slot, expected)  # exclude process startup from the samples
        for mode in ("full", "compact", "compact", "full"):
            samples[mode].append(_run_pool(pools[mode], slot, expected))

    full_input = {sample["input_bytes"] for sample in samples["full"]}
    compact_input = {sample["input_bytes"] for sample in samples["compact"]}
    assert len(full_input) == len(compact_input) == 1
    assert 0 < compact_input.pop() < full_input.pop()
    with capfd.disabled():
        print("GEN2_WORKER_AB", json.dumps({
            "players": len(slot.players),
            "editions": len(slot.authorities),
            "matches": len(expected),
            "workers": 2,
            "snapshot_fingerprint": slot.snapshot_fingerprint,
            "match_digest": hashlib.sha256(json.dumps(expected, sort_keys=True).encode("utf-8")).hexdigest(),
            "parent": parent,
            "samples": samples,
            "median_ms": {
                mode: median(sample["wall_ms"] for sample in runs)
                for mode, runs in samples.items()
            },
        }, sort_keys=True), flush=True)
