"""Negative checks against real evidence produced by the Phase 2 boundary job."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from matrix import compare, records, validate_segment
from serial_evidence import checked_saves, require_serial


def read_trace(name):
    lines = (Path("evidence") / name).read_text().splitlines()
    return [json.loads(line) for line in lines if line.startswith('{"op":')]


class EvidenceChecks(unittest.TestCase):
    def setUp(self):
        self.base = records(read_trace("1B-0.jsonl"), "week")
        self.candidate = records(read_trace("2C-0.jsonl"), "week")
        compare(self.base, self.candidate, roots=True)

    def test_change_in_ordered_evidence(self):
        for field in ("commands", "matches", "saved"):
            with self.subTest(field=field):
                changed = deepcopy(self.candidate)
                changed[0][field][0][-1] = "changed"
                with self.assertRaises(RuntimeError):
                    compare(self.base, changed, roots=True)

    def test_history_accumulator(self):
        self.candidate[-1]["logical"]["history"]["lifecycle.states"][1] = "changed"
        with self.assertRaises(RuntimeError):
            compare(self.base, self.candidate, roots=True)

    def test_restart_requires_same_root_and_replay(self):
        previous = read_trace("2C-4.jsonl")
        restart = read_trace("2C-8.jsonl")
        validate_segment(restart, previous, 0)
        with self.assertRaises(RuntimeError):
            validate_segment([row for row in restart if row["op"] != "replay"], previous, 0)
        restart[0]["root"] = "changed"
        with self.assertRaises(RuntimeError):
            validate_segment(restart, previous, 0)

    def test_missing_counters_or_worker_traffic(self):
        reuse = {"reused_results": 16, "composed_slots": 2}
        require_serial("C", reuse, reuse)
        require_serial("B", {}, {})
        for key, value in (("transfer_bytes", 1), ("restarts", 1), ("parent_fallback", 1),
                           ("reused_results", 0), ("composed_slots", 4)):
            with self.subTest(key=key):
                with self.assertRaises(RuntimeError):
                    require_serial("C", {**reuse, key: value}, reuse)
        with self.assertRaises(RuntimeError):
            require_serial("S", reuse, reuse)
        with self.assertRaises(RuntimeError):
            require_serial("C", reuse, {})

    def test_unmatched_save_measurement(self):
        original = self.candidate[0]
        self.assertTrue(checked_saves(original))
        for field, value in (("revision", "other"), ("cpu", -1), ("through_commit", -1)):
            with self.subTest(field=field):
                changed = deepcopy(original)
                changed["save_latencies"][0][field] = value
                with self.assertRaises(RuntimeError):
                    checked_saves(changed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
