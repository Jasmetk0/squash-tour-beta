"""EXPERIMENT — DO NOT MERGE. Parallel MatchEngine work inside one Global Simulation Slot.

The matches of one slot are independent: production ``calculate_match(slot,
item)`` is a pure function of the slot's frozen snapshot (players, health,
projections) and the item's own seed. ``G2_PARALLEL=N`` (N >= 1) replaces
``accept_slot`` by a wrapper that computes the selected matches in a pool of N
worker processes and hands the results to the UNCHANGED production
``accept_slot`` (which still runs every check and sorts by match id, so the
write order is deterministic and independent of completion order).

* Transfer: one canonical slot JSON per worker chunk; a worker returns each
  match as its canonical JSON, decoded strictly in the parent.
* Retry: a crashed worker (``BrokenProcessPool``) restarts the pool and the
  missing chunks are recomputed (deterministic: same seeds, same inputs);
  after ``MAX_RESTARTS`` the parent computes them itself.
* ``G2_PARALLEL_CHECK=1``: every parallel result is compared with the
  sequential computation in the parent (canonical JSON, byte for byte).
* ``G2_PARALLEL_CRASH_ONCE=<path>``: test hook; while the file exists a worker
  deletes it and exits abruptly before its next match.
"""

from __future__ import annotations

import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

MAX_RESTARTS = 2
_installed = {}


def _worker_init():
    import beta_engine.domain.tournaments.calendar_global_slots  # noqa: F401 - warm import once


def _work(slot_json, ids):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, calculate_match

    crash = os.environ.get("G2_PARALLEL_CRASH_ONCE")
    slot = GlobalSlot.model_validate_json(slot_json)
    items = {item.match_id: item for item in slot.scheduled}
    out = []
    for match_id in ids:
        if crash and os.path.exists(crash):
            os.remove(crash)
            os._exit(17)
        out.append((match_id, calculate_match(slot, items[match_id]).model_dump_json()))
    return out


class SlotPool:
    def __init__(self, workers):
        self.workers = workers
        self.pool = None
        self.stats = {"slots": 0, "matches": 0, "restarts": 0, "parent_fallback": 0,
                      "transfer_bytes": 0, "seconds": 0.0, "checked": 0}

    def _pool(self):
        if self.pool is None:
            ctx = multiprocessing.get_context("forkserver")
            ctx.set_forkserver_preload(["beta_engine.domain.tournaments.calendar_global_slots"])
            self.pool = ProcessPoolExecutor(self.workers, mp_context=ctx, initializer=_worker_init)
        return self.pool

    def close(self):
        if self.pool is not None:
            self.pool.shutdown(cancel_futures=True)
            self.pool = None

    def _run_chunks(self, slot_json, chunks):
        """Canonical match texts of ``chunks``; chunks still missing after every restart."""
        texts, missing = {}, list(chunks)
        for _ in range(MAX_RESTARTS + 1):
            if not missing:
                break
            pool = self._pool()
            futures = [(chunk, pool.submit(_work, slot_json, chunk)) for chunk in missing]
            missing = []
            for chunk, future in futures:
                try:
                    texts.update(future.result())
                    self.stats["transfer_bytes"] += len(slot_json)
                except BrokenProcessPool:
                    missing.append(chunk)
            if missing:
                self.stats["restarts"] += 1
                self.close()
        return texts, missing

    def _check(self, slot, items, results, sequential):
        for item in items:
            if sequential(slot, item).model_dump_json() != results[item.match_id].model_dump_json():
                raise AssertionError(f"Parallel match {item.match_id} differs from the sequential one")
            self.stats["checked"] += 1

    def compute(self, slot, items, sequential):
        """{match_id: CalendarContinuationMatch} of ``items`` (parallel, deterministic)."""
        from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch

        started = time.perf_counter()
        ids = [item.match_id for item in items]
        chunks = [ids[i::self.workers] for i in range(self.workers) if ids[i::self.workers]]
        texts, missing = self._run_chunks(slot.model_dump_json(), chunks)
        results = {mid: CalendarContinuationMatch.model_validate_json(text) for mid, text in texts.items()}
        self.stats["transfer_bytes"] += sum(len(t) for t in texts.values())
        by_id = {item.match_id: item for item in items}
        for mid in (mid for chunk in missing for mid in chunk):  # the pool kept failing: the parent computes
            results[mid] = sequential(slot, by_id[mid])
            self.stats["parent_fallback"] += 1
        if os.environ.get("G2_PARALLEL_CHECK") == "1":
            self._check(slot, items, results, sequential)
        self.stats["slots"] += 1
        self.stats["matches"] += len(items)
        self.stats["seconds"] += time.perf_counter() - started
        return results


def install(workers):
    """Route production ``accept_slot`` through a pool of ``workers`` processes."""
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    if _installed:
        return _installed["pool"]
    original, sequential = slots.accept_slot, slots.calculate_match
    pool = SlotPool(workers)

    def accept_slot(checkpoint, slot, *, match_id=None):
        selected = [s for s in slot.remaining if match_id is None or s.match_id == match_id]
        walkovers = slots.pending_group_walkovers(checkpoint, slot) if selected else {}
        todo = [s for s in selected if s.match_id not in walkovers]
        if len(todo) < 2:
            return original(checkpoint, slot, match_id=match_id)
        results = pool.compute(slot, todo, sequential)

        def calculate_match(slot_, item):
            found = results.pop(item.match_id, None) if slot_ is slot else None
            return found if found is not None else sequential(slot_, item)

        slots.calculate_match = calculate_match
        try:
            return original(checkpoint, slot, match_id=match_id)
        finally:
            slots.calculate_match = sequential

    slots.accept_slot = accept_slot
    _installed.update(pool=pool, original=original)
    return pool


def install_from_env():
    workers = int(os.environ.get("G2_PARALLEL", "0") or 0)
    return install(workers) if workers >= 1 else None
