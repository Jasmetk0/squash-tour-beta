"""Compare candidate compact workers against the archived FAX domain's serial replay."""

from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path

from beta_engine.domain.players.calendar_continuation_match import continuation_states
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, accept_slot


def match_hashes(matches):
    result = {m.match_id: hashlib.sha256(m.model_dump_json().encode("utf-8")).hexdigest() for m in matches}
    assert len(result) == len(matches)
    return result


def compact_input(slot):
    """Export the frozen subset for this slot after full reference validation."""
    player_ids = {p.player_id for item in slot.scheduled for p in item.projections}
    return {
        "run_id": slot.run_id,
        "branch_id": slot.branch_id,
        "week": slot.week.model_dump(mode="json"),
        "snapshot_fingerprint": slot.snapshot_fingerprint,
        "source_health_fingerprint": slot.source_health_fingerprint,
        "players": [p.model_dump(mode="json") for p in continuation_states(slot, player_ids)],
        "scheduled": [m.model_dump(mode="json") for m in slot.scheduled],
    }


class FaxSlotExport:
    """Observe the reference acceptance path without changing its decisions."""

    def __init__(self, path):
        self.by_week = Counter()
        self.slots = 0
        self.memoized_slots = 0
        self.ranking_slots = 0
        self.stream = path.open("x", encoding="utf-8")

    def close(self):
        self.stream.close()

    def accept_slot(self, checkpoint, slot, *, match_id=None):
        # The isolated reference process imports this single candidate module.
        from slot_ranking import SlotDecoder

        successor, completed = accept_slot(checkpoint, slot, match_id=match_id)
        assert not completed.walkovers and not slot.accepted and match_id is None
        text = slot.model_dump_json()
        decoder = SlotDecoder()
        decoded = decoder(GlobalSlot, text)
        assert decoded.model_dump_json() == text
        assert decoded.snapshot_fingerprint == slot.snapshot_fingerprint
        self.memoized_slots += int(bool(decoder._memo))
        self.ranking_slots += int(any(a.ranking_authority is not None for a in decoded.authorities))
        record = {
            "input": compact_input(decoded),
            "expected": match_hashes(completed.accepted),
            "full_json_bytes": len(text.encode("utf-8")),
        }
        self.stream.write(json.dumps(record) + "\n")
        self.by_week[slot.week.week] += len(completed.accepted)
        self.slots += 1
        return successor, completed

    def result(self):
        assert self.by_week == {2: 35, 3: 51, 4: 86, 5: 35, 6: 51}
        assert self.slots == 38
        return {
            "week_counts": dict(self.by_week),
            "slots": self.slots,
            "slots_with_ranking_memo": self.memoized_slots,
            "slots_with_ranking_authority": self.ranking_slots,
        }


def compare_workers():
    """Run in the unmodified candidate checkout with its own match engine."""
    from beta_engine.experiment_gen2.parallel_slots import SlotPool, SlotWorkerInput

    ids = set()
    full_bytes = 0
    result_bytes = 0
    reply_bytes = 0
    with Path("slots.jsonl").open(encoding="utf-8") as stream, closing(SlotPool(4, worker_input="compact")) as pool:
        for line in stream:
            record = json.loads(line)
            slot = SlotWorkerInput.model_validate_json(json.dumps(record["input"]))
            assert slot.scheduled
            matches = pool.compute(slot, slot.scheduled)
            result_bytes += sum(len(m.result.model_dump_json().encode("utf-8")) for m in matches)
            reply_bytes += sum(len(m.model_dump_json().encode("utf-8")) for m in matches)
            actual = match_hashes(matches)
            assert actual == record["expected"] and ids.isdisjoint(actual)
            ids.update(actual)
            full_bytes += record["full_json_bytes"] * min(pool.workers, len(slot.scheduled))
        assert pool.stats["matches"] == len(ids) == 258
        assert pool.stats["parent_fallback"] == 0
        assert reply_bytes == pool.stats["transfer_bytes"] - pool.stats["input_transfer_bytes"]
        return {
            "equal_match_hashes": len(ids),
            "full_json_bytes_for_same_chunks": full_bytes,
            "match_result_bytes": result_bytes,
            "reply_bytes": reply_bytes,
            "workers": pool.stats,
        }


if __name__ == "__main__":
    data = compare_workers()
    with Path("results/worker-comparison.json").open("x", encoding="utf-8") as output:
        json.dump(data, output, indent=2)
    print("CANDIDATE_FAX_MATCHES", json.dumps(data), flush=True)
