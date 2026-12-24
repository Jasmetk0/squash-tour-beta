"""Lossless L5 compression screening on generated early FAX, then optional A/B.

No production default changes. Use one generated database for the corpus
sweep, test identical canonical bytes at every level, and only generate a
second independent career for an eligible level. Only aggregates leave the
temporary directory. The screening budgets are experimental, not product
decisions about acceptable disk usage or statistically proven speedup.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
import zlib

PLAYERS, SEED, TARGET = 1040, 2030001, 70
LEVELS = (1, 3, 4, 5, 6)
MAX_BODY_GROWTH = 0.02
MIN_COMPRESSION_CPU_GAIN = 0.10
MAX_INFLATE_CPU_GROWTH = 0.10


def sweep(path):
    """Measure all unique stored bodies, with bounded one-blob-at-a-time memory."""
    from beta_engine.experiment_gen2.l5store import L5Store

    run_id = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))["run_id"]
    stat = path.stat()
    rows = {str(level): dict(body_bytes=0, compress_wall_s=0.0, compress_cpu_s=0.0,
                            inflate_verify_wall_s=0.0, inflate_verify_cpu_s=0.0)
            for level in LEVELS}
    count = raw_bytes = stored_bytes = largest_blob_bytes = 0
    with closing(L5Store.inspection_reader(path.resolve(), run_id, (stat.st_dev, stat.st_ino))) as store:
        for digest, stored in store.db.execute("SELECT digest, body FROM l5_blobs ORDER BY digest"):
            raw = store._inflate_bytes(digest, stored)
            raw.decode("utf-8")  # Require the same valid canonical text as get_blob.
            raw_bytes += len(raw)
            stored_bytes += len(stored)
            largest_blob_bytes = max(largest_blob_bytes, len(raw))
            # Rotate levels for each deterministic digest-ordered row, to avoid
            # systematically warming the CPU/cache for the same variant.
            offset = count % len(LEVELS)
            for level in LEVELS[offset:] + LEVELS[:offset]:
                wall, cpu = time.perf_counter(), time.process_time()
                packed = zlib.compress(raw, level)
                row = rows[str(level)]
                row["compress_wall_s"] += time.perf_counter() - wall
                row["compress_cpu_s"] += time.process_time() - cpu
                row["body_bytes"] += len(packed)
                if level == 6 and packed != stored:
                    raise RuntimeError("Generated baseline body does not match default zlib 6")
                wall, cpu = time.perf_counter(), time.process_time()
                inflated = store._inflate_bytes(digest, packed)
                row["inflate_verify_wall_s"] += time.perf_counter() - wall
                row["inflate_verify_cpu_s"] += time.process_time() - cpu
                if inflated != raw:
                    raise RuntimeError("Compression candidate changed canonical bytes")
                del inflated, packed
            count += 1
    if not count or rows["6"]["body_bytes"] != stored_bytes or not raw_bytes:
        raise RuntimeError("Incomplete generated corpus")
    return dict(unique_blobs=count, raw_bytes=raw_bytes, stored_body_bytes=stored_bytes,
                largest_blob_bytes=largest_blob_bytes, levels=rows)


def select_level(corpus):
    rows = corpus["levels"]
    base = rows["6"]
    viable = []
    for level in LEVELS:
        if level == 6:
            continue
        row = rows[str(level)]
        if (row["body_bytes"] <= base["body_bytes"] * (1 + MAX_BODY_GROWTH)
                and row["compress_cpu_s"] <= base["compress_cpu_s"] * (1 - MIN_COMPRESSION_CPU_GAIN)
                and row["inflate_verify_cpu_s"] <= base["inflate_verify_cpu_s"] * (1 + MAX_INFLATE_CPU_GROWTH)):
            viable.append(level)
    return min(viable, key=lambda level: rows[str(level)]["compress_cpu_s"]) if viable else None


def child(output, path, level, scan):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.l5store import L5Store

    original = bench._exec_and_save
    constructor = L5Store.__init__
    put = L5Store.put_blob
    commands = []
    metrics = dict(level=level, put_calls=0, put_wall_s=0.0, put_cpu_s=0.0,
                   newly_written_blobs=0)

    def configured(self, *args, **kwargs):
        if "compression_level" in kwargs:
            raise RuntimeError("Unexpected explicit compression-level override in benchmark")
        if level == 6:
            # Exercise the unchanged actual default in the baseline.
            return constructor(self, *args, **kwargs)
        return constructor(self, *args, compression_level=level, **kwargs)

    def observed_put(self, *args, **kwargs):
        if self._compression_level != level:
            raise RuntimeError("Unexpected store compression level in writer")
        before = self.counters.blobs_written
        wall, cpu = time.perf_counter(), time.process_time()
        result = put(self, *args, **kwargs)
        metrics["put_wall_s"] += time.perf_counter() - wall
        metrics["put_cpu_s"] += time.process_time() - cpu
        metrics["put_calls"] += 1
        metrics["newly_written_blobs"] += self.counters.blobs_written - before
        return result

    def measured(rt, action, command_id, **kwargs):
        ordinal = rt.cp.week.ordinal
        result = original(rt, action, command_id, **kwargs)
        commands.append((ordinal, action, command_id, rt.head_id, rt.head_root, canonical_hash(result)))
        return result

    with patch.object(bench, "_exec_and_save", measured), patch.object(
            L5Store, "__init__", configured), patch.object(L5Store, "put_blob", observed_put):
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2,
                                     target_ordinal=TARGET, db_path=path,
                                     verify_reopen_restore=True, verbose=False)
    if [row[0] for row in commands if row[1] in {"transition", "season-transition"}] != list(range(TARGET)):
        raise RuntimeError("Missing weekly Saved boundaries")
    if len({r[3] for r in commands}) != len(commands):
        raise RuntimeError("A command lacks its own Saved revision")
    cfg = report["config"]
    if (cfg["players"], cfg["seed"], cfg["planned_seasons"], cfg["target_ordinal"], cfg["cpp_canonical"]) != (
            PLAYERS, SEED, 2, TARGET, "on"):
        raise RuntimeError("Unexpected benchmark inputs")
    if report["serialization"].get("fallback", 0) or not report["serialization"].get("calls"):
        raise RuntimeError("Native writer proof unavailable")
    counts = report["sporting_counts"]
    if (counts["total_matches_played"] != 866 or counts["ordinary_editions_confirmed"] != 14
            or counts["ordinary_editions_drawn"] != 18):
        raise RuntimeError("Unexpected early FAX workload")
    integrity = dict(report["integrity"])
    if integrity.get("restore_check"):
        integrity["restore_check"] = {k:v for k,v in integrity["restore_check"].items() if not k.endswith("_s")}
    keys = ("season1_wall_s", "total_wall_s", "total_cpu_s", "cold_reopen_s",
            "audit_checkpoint_s", "peak_rss_mb", "wal_checkpoint_s")
    metrics.update({k:report["totals"][k] for k in keys})
    metrics.update(dict(saved_commands=len(commands), matches=counts["total_matches_played"],
                        sqlite=report["sqlite"]))
    for field in ("entry_s", "draw_s", "slot_s", "confirm_s", "transition_s"):
        metrics["s1_" + field] = sum(row[field] for row in report["weeks"] if row["season"] == 1)
    if not metrics["put_calls"] or not metrics["newly_written_blobs"]:
        raise RuntimeError("No actual content-addressed writes")
    identity = {"config":cfg, "commands":commands, "head":integrity,
                "digest":report["saved_state_digest"], "finals":report["finals_reservations"],
                "counts":counts}
    data = {"identity":identity, "metrics":metrics}
    if scan:
        data["corpus"] = sweep(path)
    output.write_text(json.dumps(data), encoding="utf-8")


def leg(level, scan, folder):
    if __package__:
        from .gen2_benchmark_runner import safe_probe
    else:
        from gen2_benchmark_runner import safe_probe

    before = safe_probe(folder)
    result = folder / f"private-{level}.json"
    db = folder / f"career-{level}.sqlite"
    log = folder / f"private-{level}.log"
    print(f"Starting generated FAX level {level} (scan={scan})", flush=True)
    env = os.environ.copy()
    with log.open("x", encoding="utf-8") as stream:
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "child",
                               str(result), str(db), str(level), str(int(scan))],
                              env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=3600, check=False)
    if proc.returncode:
        # Do not log paths, source identities or sporting rows from the private child.
        raise RuntimeError(f"Generated level {level} failed: exit {proc.returncode}")
    result_data = json.loads(result.read_text(encoding="utf-8"))
    result_data["metrics"].update(runner_before=before, runner_after=safe_probe(folder))
    print("Completed level " + str(level) + ": " + json.dumps(result_data["metrics"], sort_keys=True), flush=True)
    return result_data


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), bool(int(sys.argv[5])))
        return
    if __package__:
        from .gen2_benchmark_runner import assess_runner
    else:
        from gen2_benchmark_runner import assess_runner

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expected-sha", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if sha != args.expected_sha:
        raise RuntimeError("Unexpected source revision")
    result = dict(status="in_progress", tested_sha=sha,
                  screening=dict(max_body_growth=MAX_BODY_GROWTH,
                                 min_compression_cpu_gain=MIN_COMPRESSION_CPU_GAIN,
                                 max_inflate_cpu_growth=MAX_INFLATE_CPU_GROWTH))
    try:
        with tempfile.TemporaryDirectory(prefix="gen2-codec-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
            folder = Path(tmp)
            base = leg(6, True, folder)
            result.update(baseline=base["metrics"], corpus=base["corpus"],
                          runner_assessment=assess_runner([base["metrics"]]))
            level = select_level(base["corpus"])
            result["selected_level"] = level
            print("CODEC_CORPUS " + json.dumps(base["corpus"], sort_keys=True), flush=True)
            if level is None:
                result["status"] = "no_level_met_screen"
            else:
                candidate = leg(level, False, folder)
                result["candidate"] = candidate["metrics"]
                result["runner_assessment"] = assess_runner([base["metrics"], candidate["metrics"]])
                result["runner_probe_scope"] = "baseline probe spans simulation plus corpus sweep; engine wall excludes sweep"
                if base["identity"] != candidate["identity"]:
                    raise RuntimeError("Exact Saved/receipt parity failed")
                a, b = base["metrics"], candidate["metrics"]
                if (a["put_calls"], a["newly_written_blobs"]) != (b["put_calls"], b["newly_written_blobs"]):
                    raise RuntimeError("Different write workload")
                result["exact_all_command_saved_and_result_parity"] = True
                metrics = ("put_wall_s", "put_cpu_s", "season1_wall_s", "total_wall_s",
                           "total_cpu_s", "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")
                result["change_pct"] = {k: (b[k] / a[k] - 1) * 100 for k in metrics if a[k] > 0}
                db_ratio = (b["sqlite"]["db_bytes_after_checkpoint"]
                            / a["sqlite"]["db_bytes_after_checkpoint"])
                result["change_pct"]["sqlite_after_checkpoint"] = (db_ratio - 1) * 100
                result["status"] = "paired_candidate_measured"
                result["within_experimental_db_budget"] = db_ratio <= 1 + MAX_BODY_GROWTH
                result["hold"] = (db_ratio > 1 + MAX_BODY_GROWTH
                                  or b["put_wall_s"] >= a["put_wall_s"]
                                  or b["total_wall_s"] >= a["total_wall_s"]
                                  or bool(result["runner_assessment"]["flags"]))
            args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print("CODEC_RESULT " + json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        result.update(status="failed", error_type=type(exc).__name__)
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
