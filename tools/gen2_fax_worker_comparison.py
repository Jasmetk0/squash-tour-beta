"""Compare candidate slot components during strict replay with the pinned FAX domain."""

from collections import Counter

from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, accept_slot

# Only this isolated process puts the two candidate modules on its import path.
from parallel_slots import SlotPool
from slot_ranking import SlotDecoder


class FaxWorkerComparison:
    """Observe the reference acceptance path without changing its decisions."""

    def __init__(self):
        self.pool = SlotPool(4, worker_input="compact")
        self.ids = set()
        self.by_week = Counter()
        self.slots = 0
        self.memoized_slots = 0
        self.full_wire_bytes = 0

    def close(self):
        self.pool.close()

    def accept_slot(self, checkpoint, slot, *, match_id=None):
        successor, completed = accept_slot(checkpoint, slot, match_id=match_id)
        assert not completed.walkovers and not slot.accepted and match_id is None
        text = slot.model_dump_json()
        decoder = SlotDecoder()
        decoded = decoder(GlobalSlot, text)
        assert decoded.model_dump_json() == text
        assert decoded.snapshot_fingerprint == slot.snapshot_fingerprint
        self.memoized_slots += int(bool(decoder._memo))
        items = tuple(decoded.remaining)
        assert items
        self.full_wire_bytes += len(text.encode("utf-8")) * min(self.pool.workers, len(items))
        matches = self.pool.compute(decoded, items)
        actual = {m.match_id: m.model_dump_json() for m in matches}
        expected = {m.match_id: m.model_dump_json() for m in completed.accepted}
        assert actual == expected and len(actual) == len(items) == len(matches)
        assert self.ids.isdisjoint(actual)
        self.ids.update(actual)
        self.by_week[slot.week.week] += len(actual)
        self.slots += 1
        return successor, completed

    def result(self):
        assert self.by_week == {2: 35, 3: 51, 4: 86, 5: 35, 6: 51}
        assert self.pool.stats["matches"] == len(self.ids)
        assert self.pool.stats["parent_fallback"] == 0
        return {
            "matches": len(self.ids),
            "week_counts": dict(self.by_week),
            "slots": self.slots,
            "slots_with_ranking_memo": self.memoized_slots,
            "full_json_bytes_for_same_chunks": self.full_wire_bytes,
            "workers": self.pool.stats,
        }
