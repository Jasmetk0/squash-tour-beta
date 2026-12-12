"""EXPERIMENT — DO NOT MERGE. Parallel MatchEngine work inside one Global Simulation Slot.

The matches of one slot are independent: production ``calculate_match(slot,
item)`` is a pure function of the slot's frozen snapshot (players, health,
projections) and the item's own seed. ``G2_PARALLEL=N`` (N >= 1) selects
a store-local wrapper that computes the selected matches in a pool of N
worker processes and hands the results to the production
``accept_slot`` (which still runs every check and sorts by match id, so the
write order is deterministic and independent of completion order).

* Transfer (``G2_PARALLEL_TRANSFER``): ``json`` (default) — one canonical
  slot JSON per worker chunk; a worker returns each match as its canonical
  JSON, decoded strictly in the parent. ``pickle`` — the worker returns the
  pickled production model, restored WITHOUT validation in the parent (the
  worker is the same code in a child process of the same user: no new trust
  boundary, but no strict decode either; ``G2_PARALLEL_CHECK`` still compares
  every match with the sequential computation).
* Input (G2_PARALLEL_INPUT): full (default) or compact. Compact sends only the
  fields used by calculate_match, from the already validated parent slot.
  The parent keeps the full slot and continues to apply the normal checks.
* Decode (G2_PARALLEL_DECODE): batch (default) or ready (strict JSON only).
  A raw observer requires the original whole-slot callback before decoding.
* Retry: a crashed worker (``BrokenProcessPool``) restarts the pool and the
  missing chunks are recomputed (deterministic: same seeds, same inputs);
  after ``MAX_RESTARTS`` the parent computes them itself.
* ``G2_PARALLEL_CHECK=1``: every parallel result is compared with the
  sequential computation in the parent (canonical JSON, byte for byte).
* ``G2_PARALLEL_CRASH_ONCE=<path>``: test hook; while the file exists a worker
  deletes it and exits abruptly before its next match.
"""

from __future__ import annotations

import importlib
import multiprocessing
import os
import pickle
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.calendar_global_slots import (
    FrozenCanonicalSlotMatch,
    FrozenGroupSlotMatch,
    FrozenSlotMatch,
    GlobalSlot,
)

MAX_RESTARTS = 2


def _worker_init():
    importlib.import_module("beta_engine.domain.tournaments.calendar_global_slots")  # warm import once


def transfer():
    mode = os.environ.get("G2_PARALLEL_TRANSFER", "json")
    if mode not in ("json", "pickle"):
        raise ValueError("G2_PARALLEL_TRANSFER must be json or pickle")
    return mode


class SlotWorkerInput(FrozenInput):
    """Read-only inputs for match calculation, with the parent's exact slot fingerprint."""

    run_id: str
    branch_id: str
    week: RunWeekPosition
    snapshot_fingerprint: str
    source_health_fingerprint: str
    players: tuple[PlayerSportingRecord, ...]
    scheduled: tuple[FrozenSlotMatch | FrozenGroupSlotMatch | FrozenCanonicalSlotMatch, ...]

    @classmethod
    def from_slot(cls, slot: GlobalSlot, items):
        return cls(
            run_id=slot.run_id,
            branch_id=slot.branch_id,
            week=slot.week,
            snapshot_fingerprint=slot.snapshot_fingerprint,
            source_health_fingerprint=slot.source_health_fingerprint,
            players=slot.players,
            scheduled=tuple(items),
        )


def _work(slot_json, ids, mode="json", *, compact=False):
    from beta_engine.domain.tournaments.calendar_global_slots import calculate_match

    crash = os.environ.get("G2_PARALLEL_CRASH_ONCE")
    schema = SlotWorkerInput if compact else GlobalSlot
    slot = schema.model_validate_json(slot_json)
    items = {item.match_id: item for item in slot.scheduled}
    out = []
    for match_id in ids:
        if crash and os.path.exists(crash):
            os.remove(crash)
            os._exit(17)
        match = calculate_match(slot, items[match_id])
        out.append((match_id, pickle.dumps(match, pickle.HIGHEST_PROTOCOL) if mode == "pickle"
                     else match.model_dump_json()))
    return out


class SlotPool:
    def __init__(self, workers):
        self.observer = None
        self.workers = workers
        self.mode = transfer()
        decode = os.environ.get("G2_PARALLEL_DECODE", "batch")
        if decode not in ("batch", "ready") or (decode == "ready" and self.mode != "json"):
            raise ValueError("G2_PARALLEL_DECODE must be batch or ready (JSON only)")
        self.decode_ready = decode == "ready"
        worker_input = os.environ.get("G2_PARALLEL_INPUT", "full")
        if worker_input not in ("full", "compact"):
            raise ValueError("G2_PARALLEL_INPUT must be full or compact")
        self.compact_input = worker_input == "compact"
        self.pool = None
        self.stats = {"slots": 0, "matches": 0, "restarts": 0, "parent_fallback": 0,
                      "transfer_bytes": 0, "input_transfer_bytes": 0, "seconds": 0.0,
                      "checked": 0, "worker_input": worker_input}

    def _pool(self):
        if self.pool is None:
            ctx = multiprocessing.get_context("forkserver")
            ctx.set_forkserver_preload(["beta_engine.domain.tournaments.calendar_global_slots"])
            self.pool = ProcessPoolExecutor(self.workers, mp_context=ctx, initializer=_worker_init)
        return self.pool

    def _worker_hwm_mb(self):
        """Sum of the live workers' peak RSS (VmHWM): the pool's own memory cost."""
        total = 0
        for pid in list(getattr(self.pool, "_processes", None) or {}):
            try:
                with open(f"/proc/{pid}/status") as status:
                    total += next(int(line.split()[1]) for line in status if line.startswith("VmHWM:"))
            except (OSError, StopIteration):
                continue
        return total // 1024

    def close(self):
        if self.pool is not None:
            self.pool.shutdown(cancel_futures=True)
            self.pool = None

    def _run_chunks(self, slot_json, chunks):
        """Canonical match texts of ``chunks``; chunks still missing after every restart."""
        texts, missing = {}, list(chunks)
        byte_count = len(slot_json.encode("utf-8"))
        for _ in range(MAX_RESTARTS + 1):
            if not missing:
                break
            pool = self._pool()
            futures = [
                (chunk, pool.submit(_work, slot_json, chunk, self.mode, compact=self.compact_input))
                for chunk in missing
            ]
            missing = []
            for chunk, future in futures:
                try:
                    texts.update(future.result())
                    self.stats["input_transfer_bytes"] += byte_count
                    self.stats["transfer_bytes"] += byte_count
                except BrokenProcessPool:
                    missing.append(chunk)
            if missing:
                self.stats["restarts"] += 1
                self.close()
        return texts, missing

    def _decode_chunk(self, chunk, pairs):
        """Validate one complete JSON reply before publishing any of its matches."""
        from beta_engine.domain.players.calendar_continuation_match import (
            CalendarContinuationMatch,
        )

        if [mid for mid, _ in pairs] != chunk:
            raise ValueError("Worker reply does not match the ordered chunk IDs")
        results, size = {}, 0
        for mid, text in pairs:
            match = CalendarContinuationMatch.model_validate_json(text)
            if match.match_id != mid:
                raise ValueError("Decoded match ID differs from worker reply")
            results[mid] = match
            size += len(text.encode("utf-8"))
        return results, size

    def _decode_ready(self, wire, chunks):
        """Release completed futures as we go. Publish replies in D's submission/retry order."""
        pending = list(range(len(chunks)))
        input_size = len(wire.encode("utf-8"))
        results, output_size, errors = {}, 0, []
        for _ in range(MAX_RESTARTS + 1):
            if not pending:
                break
            pool = self._pool()
            live, done = {}, {}
            for i in pending:
                try:
                    live[pool.submit(_work, wire, chunks[i], self.mode, compact=self.compact_input)] = i
                except BrokenProcessPool:
                    break  # Collect already submitted work before retrying the rest.
            for future in as_completed(live):
                i = live.pop(future)
                try:
                    pairs = future.result()
                except BrokenProcessPool:
                    continue
                finally:
                    del future
                self.stats["input_transfer_bytes"] += input_size
                self.stats["transfer_bytes"] += input_size
                try:
                    done[i], size = self._decode_chunk(chunks[i], pairs)
                    output_size += size
                except ValueError as exc:
                    # Complete transport accounting before raising the first invalid
                    # reply in submission order. Never retry or fall back on bad data.
                    done[i] = exc
                finally:
                    del pairs
            for i in pending:
                if i in done:
                    if isinstance(done[i], ValueError):
                        errors.append(done[i])
                    else:
                        results.update(done[i])
            pending = [i for i in pending if i not in done]
            if pending:
                self.stats["restarts"] += 1
                self.close()
        if errors:
            raise errors[0]
        self.stats["transfer_bytes"] += output_size
        return results, [chunks[i] for i in pending]

    def _check(self, slot, items, results, sequential):
        for item in items:
            if sequential(slot, item).model_dump_json() != results[item.match_id].model_dump_json():
                raise AssertionError(f"Parallel match {item.match_id} differs from the sequential one")
            self.stats["checked"] += 1

    def _slot_json(self, slot, items):
        if self.compact_input:
            return SlotWorkerInput.from_slot(slot, items).model_dump_json()
        return slot.model_dump_json()

    def compute(self, slot, items, sequential):
        """{match_id: CalendarContinuationMatch} of ``items`` (parallel, deterministic)."""
        from beta_engine.domain.players.calendar_continuation_match import (
            CalendarContinuationMatch,
        )

        started = time.perf_counter()
        ids = [item.match_id for item in items]
        chunks = [ids[i::self.workers] for i in range(self.workers) if ids[i::self.workers]]
        wire = self._slot_json(slot, items)
        if self.decode_ready and self.observer is None:
            if len(set(ids)) != len(ids):
                raise ValueError("Duplicate requested match IDs")
            results, missing = self._decode_ready(wire, chunks)
            del wire
        else:
            texts, missing = self._run_chunks(wire, chunks)
            if self.observer is not None:
                self.observer(slot, items, wire, chunks, texts)
            del wire
            if self.mode == "pickle":
                results = {mid: pickle.loads(data) for mid, data in texts.items()}
                if any(type(m) is not CalendarContinuationMatch for m in results.values()):
                    raise TypeError("A worker returned something other than a CalendarContinuationMatch")
            else:
                results = {mid: CalendarContinuationMatch.model_validate_json(text) for mid, text in texts.items()}
            self.stats["transfer_bytes"] += sum(
                len(t.encode("utf-8")) if isinstance(t, str) else len(t) for t in texts.values()
            )
        by_id = {item.match_id: item for item in items}
        for mid in (mid for chunk in missing for mid in chunk):  # the pool kept failing: the parent computes
            results[mid] = sequential(slot, by_id[mid])
            self.stats["parent_fallback"] += 1
        if os.environ.get("G2_PARALLEL_CHECK") == "1":
            self._check(slot, items, results, sequential)
        self.stats["slots"] += 1
        self.stats["worker_hwm_mb"] = max(self.stats.get("worker_hwm_mb", 0), self._worker_hwm_mb())
        self.stats["matches"] += len(items)
        self.stats["seconds"] += time.perf_counter() - started
        return results

    def accept_slot(self, checkpoint, slot, *, match_id=None):
        from beta_engine.domain.tournaments import calendar_global_slots as slots

        selected = [s for s in slot.remaining if match_id is None or s.match_id == match_id]
        walkovers = slots.pending_group_walkovers(checkpoint, slot) if selected else {}
        todo = [s for s in selected if s.match_id not in walkovers]
        if len(todo) < 2:
            return slots.accept_slot(checkpoint, slot, match_id=match_id)
        results = self.compute(slot, todo, slots.calculate_match)

        def lookup(source, item):
            if source is not slot:
                raise ValueError("Parallel match requested for another slot")
            return results.pop(item.match_id)

        return slots.accept_slot(checkpoint, slot, match_id=match_id, _calculate=lookup)


def install_from_env():
    workers = int(os.environ.get("G2_PARALLEL", "0") or 0)
    return SlotPool(workers) if workers >= 1 else None
