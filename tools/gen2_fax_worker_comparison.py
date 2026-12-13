"""Compare serial event encodings against the archived FAX domain's serial replay."""

from collections import Counter
from time import perf_counter, process_time
from types import SimpleNamespace
import hashlib
import json
from pathlib import Path

from beta_engine.domain.players.calendar_continuation_match import continuation_states
from beta_engine.experiment_gen2.ledger import u_text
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
            "slot": text,
            "input": compact_input(decoded),
            "event": event_digest(u_text(completed.model_dump(mode="json"))),
            "expected": match_hashes(completed.accepted),
            "order": [m.match_id for m in completed.accepted],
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


def event_digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def measure(record, reuse):
    from beta_engine.domain.tournaments.calendar_global_slots import calculate_match, global_replay_projection_scope
    from beta_engine.experiment_gen2.slot_encoding import SlotEncoding

    slot = GlobalSlot.model_validate_json(record["slot"])
    assert slot.model_dump_json() == record["slot"]
    assert slot.snapshot_fingerprint == record["input"]["snapshot_fingerprint"]
    assert not slot.accepted and not slot.walkovers and slot.remaining == slot.scheduled
    owner = SimpleNamespace(run_id=slot.run_id, branch_id=slot.branch_id)
    active = reuse and len(slot.remaining) >= 2
    with global_replay_projection_scope():
        start, cpu = perf_counter(), process_time()
        encoding = SlotEncoding(owner, {}) if reuse else None
        if active:
            matches = encoding.compute_serial(slot, slot.remaining)
        else:
            matches = tuple(calculate_match(slot, item) for item in slot.remaining)
        event = slot.model_copy(update={"accepted": tuple(sorted(matches, key=lambda match: match.match_id))})
        strings = []
        for _ in range(2):
            text = encoding.compose(owner, event) if reuse else None
            if (text is not None) != active:
                raise RuntimeError("Unexpected fallback or unintended reuse")
            strings.append(text if active else u_text(event.model_dump(mode="json")))
        wall, cpu = perf_counter() - start, process_time() - cpu
    assert match_hashes(event.accepted) == record["expected"]
    assert [m.match_id for m in event.accepted] == record["order"]
    assert strings[0] == strings[1] and event_digest(strings[0]) == record["event"]
    if active:
        assert encoding.stats == {"composed_slots": 2, "reused_results": 2 * len(matches)}
    return {"wall": wall, "cpu": cpu, "matches": len(matches), "eligible": int(active),
            "reused_results": 2 * len(matches) if active else 0}


def check_negative(record):
    from pydantic import ValidationError

    # A different valid historical week must still disagree with the Saved source.
    body = json.loads(record["slot"])
    notice = body["authorities"][0]["edition"]["announcement_week"]
    assert notice["schema_version"] == "prestart_week.v1"
    notice["year_week"] = 1 if notice["year_week"] != 1 else 2
    try:
        GlobalSlot.model_validate_json(json.dumps(body))
    except ValidationError as error:
        assert "Canonical announcement differs from its Saved source" in str(error), str(error)[:800]
    else:
        raise AssertionError("A changed historical announcement was accepted")


def compare():
    totals = {"ordinary": Counter(), "reuse": Counter()}
    ids = set()
    rows = []
    validation = Counter()
    with Path("slots.jsonl").open(encoding="utf-8") as stream:
        for i, line in enumerate(stream):
            record = json.loads(line)
            check_negative(record)
            validation["changed_notice_rejected"] += 1
            assert ids.isdisjoint(record["expected"])
            ids.update(record["expected"])
            row = {"index": i, "event": record["event"]}
            for name in (("ordinary", "reuse") if i % 2 == 0 else ("reuse", "ordinary")):
                row[name] = measure(record, name == "reuse")
                totals[name].update(row[name])
            validation["accepted"] += 1
            rows.append(row)
    assert len(rows) == 38 and len(ids) == 258
    assert all(t["matches"] == len(ids) for t in totals.values())
    assert totals["reuse"]["reused_results"] > 0
    print("STRICT_SLOT_DECODING", dict(validation), flush=True)
    return {"full_slot_validation": validation, "slots": len(rows), "totals": totals, "rows": rows}


if __name__ == "__main__":
    data = compare()
    with Path("results/serial-comparison.json").open("x", encoding="utf-8") as output:
        json.dump(data, output, indent=2)
    print("SERIAL_FAX_PROOF", json.dumps(data["totals"]), flush=True)
