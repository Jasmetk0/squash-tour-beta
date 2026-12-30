"""R2 pure decision, event progression and trace-fit invariants. No child processes."""

import itertools
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from experiments.phase2_r_adaptive_workers.policy import (
    Config,
    Costs,
    Inputs,
    decide,
    engine_cap,
)
from experiments.phase2_r_adaptive_workers.simulator import Slot, compare, fit, replay

A = Config("A")
B = Config("B")
COSTS = Costs(start_ms=70, compute_ms=10, ipc_ms=1, launch_ms=2)


class PolicyTest(unittest.TestCase):
    def test_inactive_or_unknown_never_starts(self):
        x = Inputs(128, 4)
        self.assertEqual(decide(x).reason, "disabled")
        for inp in (
            replace(x, replay=True),
            replace(x, can_spawn=False),
            replace(x, failed=True),
            replace(x, live=1),
            replace(x, ready=1),
            replace(x, idle_ms=float("nan")),
            replace(x, matches=True),
            replace(x, cap=None),
            replace(x, cap=2.5),
        ):
            self.assertEqual(decide(inp, B, COSTS).keep, 0)
        for config in (
            replace(A, version="future"),
            replace(A, queue=3),
            replace(B, queue=0),
            replace(A, idle_ms=-1),
            replace(B, variant="bad"),
        ):
            self.assertEqual(decide(x, config, COSTS).reason, "config")
        for bad in (
            None,
            replace(COSTS, ipc_ms=0),
            replace(COSTS, start_ms=float("inf")),
            replace(COSTS, compute_ms=-1),
            replace(COSTS, launch_ms=True),
        ):
            self.assertEqual(decide(x, B, bad).reason, "unfitted")

    def test_a_and_b_are_distinct(self):
        self.assertEqual(decide(Inputs(16, 4), A, COSTS).keep, 4)
        self.assertEqual(decide(Inputs(15, 4), A, COSTS).reason, "startup")
        costly = replace(COSTS, start_ms=900)
        self.assertEqual(decide(Inputs(128, 4), A, costly).reason, "startup")
        cheap = Costs(1, 10, 1, 1)
        self.assertEqual(decide(Inputs(5, 4), A, cheap).keep, 0)
        # 3 and 4 need two waves, but 3 has one less launch.
        selected = decide(Inputs(5, 4), B, cheap)
        self.assertEqual((selected.keep, selected.predicted_ms), (3, 29))
        self.assertEqual(
            decide(Inputs(128, 4), B, replace(cheap, ipc_ms=10)).reason, "cost"
        )

    def test_lifecycle_and_drain(self):
        for config in (A, B):
            live = Inputs(4, 4, live=4, ready=4, can_spawn=False)
            self.assertTrue(decide(live, config, COSTS).use)
            small = replace(live, matches=1, idle_ms=999)
            self.assertEqual(decide(small, config, COSTS).keep, 4)
            self.assertEqual(
                decide(replace(small, idle_ms=1000), config, COSTS).reason,
                "idle_expired",
            )
            self.assertEqual(decide(replace(live, cap=2), config, COSTS).keep, 2)
            busy = replace(live, busy=True, cap=0)
            self.assertEqual(decide(busy, config, COSTS).reason, "drain")
            self.assertEqual(decide(busy, config, COSTS).keep, 4)
            self.assertEqual(decide(replace(busy, busy=False), config, COSTS).keep, 0)
            self.assertEqual(
                decide(Inputs(128, 4, since_close_ms=249), config, COSTS).reason,
                "cooldown",
            )
            self.assertTrue(
                decide(Inputs(128, 4, since_close_ms=250), config, COSTS).use
            )

    def test_generated_cap_and_queue_invariants(self):
        for config, size, cap, live in itertools.product(
            (A, B), (0, 1, 2, 4, 16, 128), (None, -1, 0, 1, 2, 3, 4, 8), range(5)
        ):
            for ready in range(live + 1):
                x = Inputs(size, cap, live, ready)
                d = decide(x, config, COSTS)
                self.assertEqual(d, decide(x, config, COSTS))
                self.assertIn(d.keep, (0, 2, 3, 4))
                self.assertLessEqual(d.keep, max(0, cap or 0))
                if live:
                    self.assertLessEqual(d.keep, live)
                if d.use:
                    self.assertGreaterEqual(size, 2)
                    self.assertGreaterEqual(d.keep, 2)
                    self.assertIn(d.queue, (1, 2))
                    self.assertLessEqual(d.keep * d.queue, 8)
                else:
                    self.assertEqual(d.queue, 0)

    def test_budget_delegates_to_engine(self):
        mw = SimpleNamespace(
            _count=lambda: 2, _mode=lambda: "verify", other_helpers=lambda: []
        )
        package = SimpleNamespace(match_workers=mw)
        with patch.dict("sys.modules", {"beta_engine.experiment_gen2": package}):
            self.assertEqual(engine_cap(), 2)
            mw._count = lambda: 1
            self.assertEqual(engine_cap(), 0)
            mw._count = lambda: 9
            self.assertEqual(engine_cap(), 4)
            mw.other_helpers = lambda: [object()]
            self.assertEqual(engine_cap(), 0)
            mw.other_helpers = lambda: []
            mw._mode = lambda: None
            self.assertEqual(engine_cap(), 0)


class SimulationTest(unittest.TestCase):
    def test_cold_parent_progress_and_warm_preview(self):
        slots = [Slot(4, 40, 40, cap=2), Slot(4, 40, 60, preview_ms=20, cap=2)]
        model = replay(slots, "stock", Costs(15, 10, 1, 1))
        first, second = model["timeline"]
        self.assertEqual(first["parent"], 2)
        self.assertEqual(first["accepted"], 2)
        self.assertEqual(first["wall_ms"], 33.5)
        self.assertEqual(second["wall_ms"], 24)
        self.assertEqual(second["spawned"], 0)
        self.assertEqual(model["peak_pending"], 4)

    def test_no_future_result_or_cancel_information_in_decision(self):
        current = Slot(64, 640, 645)
        previous = Slot(64, 640, 645)
        changed = replace(current, compute_ms=20, cancelled=True, preview_ms=10)
        ordinary = replay([previous, current], "B", COSTS)
        cancelled = replay([previous, changed], "B", COSTS)
        for field in ("live", "reason", "ready", "spawned"):
            self.assertEqual(
                ordinary["timeline"][1][field], cancelled["timeline"][1][field]
            )
        self.assertEqual(cancelled["discarded"], 8)
        self.assertEqual(cancelled["timeline"][1]["accepted"], 0)
        # Stale packets are paid for, never consumed as a valid next turn.
        final = replay([previous, changed, current], "B", COSTS)
        self.assertEqual(final["parent"] + final["accepted"], 128)
        self.assertEqual(final["timeline"][2]["accepted"], 64)

    def test_generated_sequence_across_cuts_and_abandoned_turns(self):
        slots = [
            Slot(
                n,
                n * 10,
                n * 10 + 3,
                gap_ms=(i % 6) * 250,
                cap=(4, 4, 2, 1, None)[i % 5],
                cancelled=i % 7 == 0,
                replay=i % 11 == 0,
            )
            for i, n in enumerate((128, 64, 16, 1, 4, 8, 2, 0) * 20)
        ]
        expected = sum(s.size for s in slots if not s.cancelled)
        for version in ("A", "B"):
            for depth in (1, 2):
                config = Config(version, queue=depth)
                model = replay(slots, version, COSTS, config=config)
                self.assertEqual(model, replay(slots, version, COSTS, config=config))
                self.assertEqual(model["parent"] + model["accepted"], expected)
                self.assertLessEqual(model["peak_pending"], 4 * depth)
                self.assertAlmostEqual(
                    model["elapsed_ms"] - model["wall_ms"], sum(s.gap_ms for s in slots)
                )
                for slot, step in zip(slots, model["timeline"], strict=True):
                    self.assertLessEqual(step["live"], slot.cap or 0)
                    self.assertEqual(
                        step["parent"] + step["accepted"],
                        slot.size if not slot.cancelled else 0,
                    )
                    if slot.replay:
                        self.assertEqual(step["live"], 0)

    def test_idle_sweep_and_cooldown(self):
        big = Slot(128, 1280, 1280)
        small = Slot(1, 10, 10, gap_ms=1001)
        model = replay([big, small, big, big], "A", COSTS)
        self.assertEqual(
            [s["reason"] for s in model["timeline"]],
            ["threshold_cold", "idle_expired", "cooldown", "threshold_cold"],
        )
        self.assertEqual(model["spawned"], 8)

    def test_reject_incomplete_or_overlapping_serial_phase(self):
        with self.assertRaises(ValueError):
            Slot(1, 0, 10)
        with self.assertRaises(ValueError):
            Slot(1, 10, 10, preview_ms=5)


def _rows(seed, ms):
    base = dict(
        case="toy", seed=seed, backend="py", block=1, status="PASS", profile=True
    )
    solo = dict(size=16, wall_ms=16 * ms + 20, compute_ms=16 * ms, accepted=0)
    pool = dict(
        size=16,
        wall_ms=10 * ms + 30,
        compute_ms=2 * ms,
        accepted=14,
        launch_ms=8,
        start_ms=78,
        ipc_ms=14,
    )
    return [
        dict(base, mode="serial", spawned=0, slots=[solo]),
        dict(base, mode="stock", spawned=4, slots=[pool]),
    ]


class OfflineTest(unittest.TestCase):
    def test_fit_and_holdout_disjoint(self):
        train = _rows(4, 10)
        held = _rows(9, 20)
        held[1]["slots"][0].update(start_ms=100, ipc_ms=28)
        self.assertEqual(fit(train), COSTS)
        result = compare(train + held, train_seeds=["4"], backend="py")
        self.assertEqual(Costs(**result["costs"]), COSTS)
        self.assertEqual(Costs(**result["environment"]), Costs(92, 20, 2, 2))
        self.assertEqual(result["simulated_median_ms"]["serial"], 340)
        self.assertEqual(result["stock_paired_n"], 1)
        self.assertEqual(result["held_seeds"], ["9"])
        record = result["records"][0]
        self.assertEqual(record["observed_stock_ms"], 230)
        self.assertEqual(
            record["trained_stock_ms"],
            replay([Slot(16, 160, 180)], "stock", COSTS)["wall_ms"],
        )
        self.assertEqual(
            result["trained_stock_median_absolute_error_ms"],
            abs(record["trained_stock_ms"] - 230),
        )
        self.assertEqual(len(record["sensitivity"]), 6)
        self.assertLessEqual(record["sensitivity"]["B.queue1"]["peak_pending"], 4)

    def test_l5_zero_match_commands_keep_preparation_time(self):
        rows = _rows(4, 10) + _rows(7, 10)
        for row in rows:
            slot = row["slots"][0]
            before = dict(
                size=0, wall_ms=100, accepted=0, launch_ms=slot.pop("launch_ms", 0)
            )
            row["commands"] = {"10-next-slot": slot, "2-draw": before}
        result = compare(rows, train_seeds=[4], backend="py")
        record = result["records"][0]
        self.assertEqual(Costs(**result["costs"]), COSTS)
        self.assertEqual(record["observed_stock_ms"], 230)
        self.assertEqual(record["models"]["serial"]["wall_ms"], 280)
        self.assertEqual(record["models"]["stock"]["timeline"][0]["spawned"], 4)
        self.assertEqual(record["models"]["A"]["timeline"][0]["spawned"], 0)

    def test_refuse_mixed_signatures_and_binary(self):
        serial, stock = _rows(4, 10)
        for changed in (
            dict(stock, signature="changed"),
            dict(stock, native_sha256="changed"),
            dict(stock, profile=False),
            dict(stock, verify=True),
        ):
            with self.assertRaises(ValueError):
                fit([serial, changed])

    def test_reject_wrong_backend_failed_incomplete_and_empty_holdout(self):
        train = _rows(4, 10)
        with self.assertRaises(ValueError):
            compare(train, train_seeds=[4], backend="py")
        with self.assertRaises(ValueError):
            fit(train + [dict(train[0], backend="native")])
        with self.assertRaises(ValueError):
            fit([train[0], dict(train[1], status="FAIL")])
        with self.assertRaises(ValueError):
            compare(train + _rows(9, 10)[:1], train_seeds=[4], backend="py")
        with self.assertRaises(ValueError):
            compare(train + _rows(9, 10), train_seeds=[4, 5], backend="py")
