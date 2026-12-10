"""Compare both experimental transports on a real frozen multi-edition slot."""

import json
import multiprocessing
from contextlib import ExitStack
from statistics import median
from time import perf_counter

import pytest
from sqlalchemy import text

from beta_engine.application.calendar_global_slot_service import prepare_global_slot
from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourService
from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
from beta_engine.experiment_gen2.parallel_slots import SlotPool, SlotWorkerInput, _work
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]


@pytest.fixture(scope="module")
def frozen_slot(tmp_path_factory):
    database = tmp_path_factory.mktemp("gen2-worker-input") / "slot.sqlite"
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        repository = ready(server)
        request = CalendarTourCommand.model_validate(command(inspect(server), "next-slot"))
        with repository._session_factory() as session:
            session.execute(text("BEGIN"))
            context, state, signed = CalendarTourService(repository)._context(session, "run", "branch")
            slot, _ = prepare_global_slot(session, context, state, request, signed=signed)

    assert len(slot.authorities) == 2
    assert all(authority.ranking_authority is not None for authority in slot.authorities)
    assert len(slot.remaining) > 1
    return slot


def test_compact_slot_worker_preserves_every_match_byte(frozen_slot, monkeypatch):
    slot = frozen_slot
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
    slot = frozen_slot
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
            "samples": samples,
            "median_ms": {
                mode: median(sample["wall_ms"] for sample in runs)
                for mode, runs in samples.items()
            },
        }, sort_keys=True), flush=True)
