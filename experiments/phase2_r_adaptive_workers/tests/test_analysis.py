"""Small deterministic analysis examples. No timing claims."""

import json
import unittest

from experiments.phase2_r_adaptive_workers.analysis import summarize


def leg(mode, order, wall, **kw):
    row = dict(
        case="small",
        seed=1,
        mode=mode,
        backend="Python",
        profile=True,
        block=0,
        order=order,
        signature="same",
        metrics={"wall_ms": wall, "survivors": 0, "tree_cpu_ms": wall / 2},
        matches=2,
        accepted=0 if mode == "serial" else 1,
        spawned=0 if mode == "serial" else 2,
        setup_ms=1,
        compute_ms=wall / 4,
        scheduler_ms=0,
        operation_ms=wall - 1,
        slots=[{"size": 2, "wall_ms": wall - 1, "ready": 0}],
        status="PASS",
    )
    row.update(kw)
    return row


class TestAnalysis(unittest.TestCase):
    def test_paired_abba(self):
        rows = [
            leg("serial", 0, 10),
            leg("A", 1, 5),
            leg("A", 2, 9),
            leg("serial", 3, 6),
        ]
        result = summarize(rows[::-1])
        a, serial = result["groups"]
        self.assertEqual(result["failures"], [])
        self.assertEqual(a["metrics"]["wall_ms"]["variance"], 8)
        self.assertIsNone(a["metrics"]["wall_ms"]["p95"])
        self.assertEqual(a["slots"][0]["metrics"]["wall_ms"]["median"], 6)
        self.assertEqual(a["vs_serial"]["wins"], 1)
        self.assertEqual(a["vs_serial"]["losses"], 1)
        self.assertEqual(a["vs_serial"]["speedup"]["max"], 2)
        self.assertEqual(a["vs_serial"]["wall_delta_ms"]["median"], -1)
        self.assertEqual(serial["metrics"]["serial_compute_fraction"]["median"], 0.25)
        self.assertAlmostEqual(serial["metrics"]["zero_compute_bound"]["median"], 4 / 3)
        json.dumps(result, allow_nan=False)

    def test_quantile_and_missing_control(self):
        result = summarize(leg("serial", i, i + 1) for i in range(20))
        group = result["groups"][0]
        self.assertEqual(group["metrics"]["wall_ms"]["p95"], 19)
        self.assertNotIn("vs_serial", group)

    def test_never_pair_across_boundaries(self):
        rows = [leg("A", 0, 10)]
        for field in (
            {"seed": 2},
            {"profile": False},
            {"backend": "Zig"},
            {"block": 1},
        ):
            with self.subTest(field=field):
                groups = summarize([*rows, leg("serial", 1, 20, **field)])["groups"]
                a = next(g for g in groups if g["mode"] == "A")
                self.assertEqual(a.get("vs_serial", {}).get("pairs", 0), 0)

    def test_sporting_and_numeric_refusals(self):
        control = leg("serial", 0, 10)
        corrupt = [
            control,
            leg("A", 1, 10, signature="different"),
            leg("A", 1, 10, head="foreign"),
            leg("A", 1, 10, verify=True),
            leg("A", 1, 10, native_sha256="changed"),
            leg("A", 1, 10, matches=1),
            leg("A", 1, 10, accepted=3),
            leg("A", 1, 10, scheduler_ms=-1),
            leg("A", 1, 10, slots=[{"size": 1, "accepted": 2}]),
            leg("A", 1, 10, metrics={"wall_ms": 10, "survivors": 1}),
            leg("A", 1, float("nan")),
        ]
        for row in corrupt:
            with self.subTest(row=row), self.assertRaises(ValueError):
                summarize([control, row])

    def test_no_compute_attribution_without_probe(self):
        row = leg("serial", 0, 10, profile=False, compute_ms=0)
        result = summarize([row])["groups"][0]
        self.assertNotIn("zero_compute_bound", result["metrics"])
        self.assertNotIn("compute_ms", result["metrics"])

    def test_keep_failure_positions(self):
        rows = [
            leg("stock", 0, 100),
            leg("B", 1, 0, status="FAIL", signature=None),
            leg("B", 2, 5),
            leg("stock", 3, 10),
        ]
        result = summarize(rows)
        b = result["groups"][0]
        self.assertEqual(b["failed"], 1)
        self.assertEqual(b["vs_stock"]["unpaired"], 1)
        self.assertEqual(b["vs_stock"]["speedup"]["median"], 2)
        self.assertEqual(result["failures"][0]["order"], 1)
        self.assertEqual(summarize(rows[1:])["groups"][0]["vs_stock"]["pairs"], 0)
