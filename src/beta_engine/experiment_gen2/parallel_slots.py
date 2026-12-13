"""Store-owned worker pool for independent matches from a fully validated slot."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
import multiprocessing
import os
import sys
import time

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.calendar_continuation_match import (
    CalendarContinuationMatch,
    continuation_effects,
    continuation_states,
)
from beta_engine.domain.players.calendar_match_state import CalendarMatchPlayerState
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.calendar_global_slots import (
    FrozenCanonicalSlotMatch,
    FrozenGroupSlotMatch,
    FrozenSlotMatch,
    GlobalSlot,
    calculate_match,
    slot_match_inputs,
)


class SlotWorkerInput(FrozenInput):
    """The parent owns the complete authority, roster and snapshot hash."""

    run_id: str
    branch_id: str
    week: RunWeekPosition
    snapshot_fingerprint: str
    source_health_fingerprint: str
    players: tuple[CalendarMatchPlayerState, ...]
    scheduled: tuple[FrozenSlotMatch | FrozenGroupSlotMatch | FrozenCanonicalSlotMatch, ...]

    @classmethod
    def from_slot(cls, slot, items):
        # continuation_effects reads only these four fields of each participant.
        player_ids = {p.player_id for item in items for p in item.projections}
        return cls(
            run_id=slot.run_id,
            branch_id=slot.branch_id,
            week=slot.week,
            snapshot_fingerprint=slot.snapshot_fingerprint,
            source_health_fingerprint=slot.source_health_fingerprint,
            players=continuation_states(slot, player_ids),
            scheduled=tuple(items),
        )


def _work(wire, ids, compact):
    model = SlotWorkerInput if compact else GlobalSlot
    slot = model.model_validate_json(wire)
    schedule = {item.match_id: item for item in slot.scheduled}
    results = tuple(calculate_match(slot, schedule[mid]).model_dump_json() for mid in ids)
    # Linux reports KiB. CPU is cumulative per process, including startup.
    peak = 0
    if sys.platform == "linux":
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return results, os.getpid(), time.process_time(), peak


def _validated_match(slot, item, text, encoding=None):
    match = CalendarContinuationMatch.model_validate_json(text)
    expected = slot_match_inputs(slot, item)
    if any(getattr(match, field) != value for field, value in expected.items()):
        raise ValueError("Worker result differs from the frozen slot inputs")
    encoded = []
    _, effects = continuation_effects(
        slot, match.input_context, match.result, match.state_policy,
        _observe_result=encoded.append if encoding is not None else None,
    )
    if match.effects != effects:
        raise ValueError("Worker result differs from the parent match effects")
    if encoded:
        encoding.capture(match, encoded[0])
    return match


class SlotPool:
    """One lazy pool per L5 store. Child processes receive no SQLite handles."""

    def __init__(self, workers, *, worker_input="compact", check=False):
        if not 1 <= workers <= 32:
            raise ValueError("Choose 1 to 32 slot workers")
        if worker_input not in {"compact", "full"}:
            raise ValueError("G2_PARALLEL_INPUT must be full or compact")
        self.workers = workers
        self.compact_input = worker_input == "compact"
        self.check = check
        self.pool = None
        self._cpu = {}
        self._peaks = {}
        self.stats = {
            "slots": 0, "matches": 0, "restarts": 0, "parent_fallback": 0,
            "input_transfer_bytes": 0, "transfer_bytes": 0, "seconds": 0.0,
            "worker_cpu_seconds": 0.0, "worker_hwm_mb": 0.0, "checked": 0,
        }

    def close(self):
        if self.pool is not None:
            self.pool.shutdown(cancel_futures=True)
            self.pool = None
            self._peaks.clear()

    def _dispatch(self, batches):
        if self.pool is None:
            self.pool = ProcessPoolExecutor(self.workers, mp_context=multiprocessing.get_context("spawn"))
        pending = []
        for items, wire in batches:
            ids = tuple(item.match_id for item in items)
            pending.append((items, self.pool.submit(_work, wire, ids, self.compact_input)))
            self.stats["input_transfer_bytes"] += len(wire)
            self.stats["transfer_bytes"] += len(wire)
        for items, future in pending:
            texts, pid, cpu, peak = future.result()
            self._cpu[pid] = max(cpu, self._cpu.get(pid, 0.0))
            self._peaks[pid] = max(peak, self._peaks.get(pid, 0))
            self.stats["worker_cpu_seconds"] = sum(self._cpu.values())
            self.stats["worker_hwm_mb"] = max(self.stats["worker_hwm_mb"], sum(self._peaks.values()) / 1024)
            self.stats["transfer_bytes"] += sum(len(text.encode("utf-8")) for text in texts)
            yield from zip(items, texts, strict=True)

    def _compute(self, slot, items, batches, encoding):
        # No writes or accepted matches until every chunk has been checked.
        # A broken pool can replay the same immutable input once, then use the parent.
        for attempt in range(2):
            try:
                results = {
                    item.match_id: _validated_match(slot, item, text, encoding)
                    for item, text in self._dispatch(batches)
                }
                return tuple(results[item.match_id] for item in items)
            except BrokenProcessPool:
                self.close()
                if attempt == 0:
                    self.stats["restarts"] += 1
        self.stats["parent_fallback"] += len(items)
        return tuple(calculate_match(slot, item) for item in items)

    def compute(self, slot, items, *, encoding=None):
        started = time.perf_counter()
        full = None if self.compact_input else slot.model_dump_json().encode("utf-8")
        batches = []
        for index in range(min(self.workers, len(items))):
            chunk = items[index::self.workers]
            wire = full
            if self.compact_input:
                wire = SlotWorkerInput.from_slot(slot, chunk).model_dump_json().encode("utf-8")
            batches.append((chunk, wire))
        matches = self._compute(slot, items, batches, encoding)
        if self.check:
            for item, match in zip(items, matches, strict=True):
                if calculate_match(slot, item).model_dump_json() != match.model_dump_json():
                    raise ValueError(f"Parallel match {item.match_id} differs from sequential calculation")
                self.stats["checked"] += 1
        self.stats["slots"] += 1
        self.stats["matches"] += len(items)
        self.stats["seconds"] += time.perf_counter() - started
        return matches


def configured_pool():
    workers = int(os.environ.get("G2_PARALLEL", "0"))
    if workers == 0:
        return None
    return SlotPool(
        workers,
        worker_input=os.environ.get("G2_PARALLEL_INPUT", "compact"),
        check=os.environ.get("G2_PARALLEL_CHECK") == "1",
    )
