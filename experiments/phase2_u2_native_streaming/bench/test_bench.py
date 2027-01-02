"""Focused deterministic tests. Invoked as a script to isolate sibling imports."""

import json
import lzma
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus
import run


class Reference:
    @staticmethod
    def encode(raw, mode):
        if mode == "stock":
            return zlib.compress(raw, 6)
        raise AssertionError("unexpected full-frame trial")

    @staticmethod
    def encode_candidate(raw, mode, stock_size, *, on_width):
        if mode != "adaptive" or stock_size != len(zlib.compress(raw, 6)):
            raise AssertionError("expected verified stock budget")
        on_width(0)
        return None


class BenchTests(unittest.TestCase):
    def test_sizes_and_partitions(self):
        def sample(split):
            result = []
            size = 0
            for kind, key, raw, original in corpus.synthetic(split, corpus.MIB):
                self.assertEqual(key, corpus.digest(raw))
                self.assertEqual(kind, json.loads(raw)["kind"])
                self.assertEqual(raw, run.unpack_stock(original, len(raw)))
                size += len(raw)
                result.append((key, len(raw)))
            self.assertEqual(size, corpus.MIB)
            self.assertGreaterEqual(len(result), 6)
            return result
        held = sample("heldout")
        self.assertEqual(held, sample("heldout"))
        self.assertTrue(set(held).isdisjoint(sample("train")))
        with self.assertRaises(ValueError):
            next(corpus.synthetic("train", corpus.MAX_RAW + 1))

    def test_sampling_schedule(self):
        schedule = list(run.schedule(["adaptive"], 1, False))
        self.assertEqual("".join(item["arm"] for item in schedule), "AAABBABAAB")
        self.assertEqual([x["mode"] for x in schedule].count("adaptive"), 4)
        self.assertEqual(len(list(run.schedule(["wide"], 1, True))), 2)
        self.assertIsNone(run.stats(range(19))["p95_nearest_rank"])
        self.assertEqual(run.stats(range(20))["p95_nearest_rank"], 18)

    def test_fallback_accounting(self):
        trial = run.Trial(Reference(), "adaptive")
        raw = b"abc" * 100
        for data, original, reason in (
            (b"[]", zlib.compress(b"[]"), "small"),
            (raw, zlib.compress(raw, 1), "envelope"),
            (raw, zlib.compress(raw, 6), "size"),
        ):
            trial.visit("slot", corpus.digest(data), data, original)
            self.assertEqual(trial.counts["reason_" + reason], 1)
        self.assertEqual(trial.counts["trial_width_code_0"], 1)
        self.assertEqual(trial.counts["fallback_records"], 3)
        self.assertEqual(trial.counts["stored_bytes"], trial.counts["stock_bytes"])
        self.assertEqual(trial.counts["stored_bytes"], trial.counts["fallback_stock_bytes"])
        with self.assertRaises(ValueError):
            trial.reconstruct(raw + b"!", zlib.compress(raw), b"", True)

    def test_one_member_and_output_bound(self):
        raw = b"x" * 4000
        for original in (zlib.compress(raw), lzma.compress(raw)):
            self.assertEqual(run.unpack_stock(original, len(raw)), raw)
            for blob, limit in ((original + b"x", len(raw)), (original, len(raw) - 1)):
                with self.assertRaises(ValueError):
                    run.unpack_stock(blob, limit)

    def test_refuse_sidecars_and_wrong_receipt(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "generated"
            source.write_bytes(b"fixture")
            receipt = corpus.file_digest(source)
            corpus.source_check(source, receipt)
            with self.assertRaises(ValueError):
                corpus.source_check(source, "0" * 64)
            for suffix in ("-wal", "-journal", "-shm"):
                sidecar = Path(str(source) + suffix)
                sidecar.touch()
                with self.assertRaises(ValueError):
                    corpus.source_check(source, receipt)
                sidecar.unlink()
            self.assertEqual(corpus.file_digest(source), receipt)

    def test_serial_reference_series(self):
        result = subprocess.run(
            [sys.executable, "-B", str(run.HERE), "--mib", "1", "--partition", "train",
             "--candidate", "wide", "--seconds", "120", "--worker-seconds", "30"],
            capture_output=True, check=True, timeout=135,
        )
        report = json.loads(result.stdout)
        self.assertEqual(report["schema"], "u2.codec.bench.1")
        self.assertEqual(report["aggregate_raw_work_bytes"], 10 * corpus.MIB)
        observations = report["observations"]
        self.assertEqual({row["exit"] for row in observations}, {0})
        self.assertEqual(len({row["input_sha256"] for row in observations}), 1)
        self.assertEqual(report["summary"]["wide"]["timings"]["B"]["encode"]["wall_ns"]["n"], 4)


if __name__ == "__main__":
    unittest.main()
