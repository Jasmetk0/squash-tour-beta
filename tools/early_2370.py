"""One #2363 early reference leg with additional strict command evidence. Private scratch only."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench
from tools import measure_gen2_frozen_slot_absence_20261222 as reference
from tools.gen2_benchmark_runner import assess_runner, safe_probe
from tools.live_match_2370 import Pool
from tools.measure_gen2_runner_reference import digest_identity
from tools.measure_live_2370 import instrument


def run(workers):
    import psutil

    flags = {"SQUASH_GEN2_CPP_CANONICAL": "on", "SQUASH_GEN2_SLOT_WORKERS": "1",
             "SQUASH_GEN2_MAX_READERS": "1", "SQUASH_GEN2_SERIAL_RESULT_BYTES": "1",
             "BETA_ENGINE_MATCH_WORKERS": "0", "PYTHONHASHSEED": "0"}
    if any(os.getenv(k) != v for k, v in flags.items()) or workers not in (1, 4):
        raise ValueError("Unexpected leg configuration")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    bench.configure_benchmark_runtime()
    parent = psutil.Process()
    metrics = {"serial": 0., "effects": 0., "prepare": 0., "n": 0, "rss": 0, "parent": 0,
               "slot_wall": 0., "slot_save": 0., "slot_execute": 0., "slot_preview": 0.}
    evidence = []
    original = bench._exec_and_save
    original_run = bench.run_benchmark
    children = []
    stop = threading.Event()

    def sample():
        while True:
            rss = parent.memory_info().rss
            metrics["parent"] = max(metrics["parent"], rss)
            metrics["rss"] = max(metrics["rss"], rss + sum(c.memory_info().rss for c in children))
            if stop.wait(.025):
                return

    def execute(rt, action, command_id, **kwargs):
        if psutil.virtual_memory().available < 768 * 1024**2:
            raise MemoryError("Insufficient host reserve")
        item = {}
        preview = rt.preview_payload

        def capture(command):
            result = preview(command)
            item["preview"] = bench.canonical_hash(result)
            return result

        is_slot = action == "next-slot"
        timers = kwargs["timers"]
        previous = timers.copy()
        context = instrument(rt, pool, metrics, item) if is_slot else patch.object(rt, "preview_payload", capture)
        with context:
            result = original(rt, action, command_id, **kwargs)
        if is_slot:
            for field in ("preview", "execute", "save"):
                key = field + "_s"
                metrics["slot_" + field] += timers[key] - previous.get(key, 0)
            metrics["slot_wall"] += timers["action:next-slot_s"] - previous.get("action:next-slot_s", 0)
        receipt = rt.receipt_ids.get(command_id)
        if not item.get("preview") or receipt is None or bench.canonical_hash(receipt.result) != bench.canonical_hash(result):
            raise RuntimeError("Missing or inconsistent command evidence")
        item["receipt"] = bench.canonical_hash(receipt.model_dump(mode="json"))
        evidence.append(item)
        return result

    def measured_run(**kwargs):
        report = original_run(**kwargs)
        metrics.update(disk=report["sqlite"]["db_bytes_after_checkpoint"],
                       reused=report["serialization"]["reused_results"])
        return report

    before = safe_probe()
    with tempfile.TemporaryDirectory() as folder:
        result = Path(folder) / "private.json"
        initial_io = parent.io_counters().write_bytes
        wall, cpu = time.perf_counter(), time.process_time()
        with (Pool(workers) if workers > 1 else nullcontext()) as pool:
            children = [psutil.Process(c.pid) for c in pool.children] if pool else []
            thread = threading.Thread(target=sample)
            thread.start()
            try:
                with (patch.object(bench, "_exec_and_save", execute),
                      patch.object(bench, "run_benchmark", measured_run)):
                    reference.child(result)
            finally:
                stop.set()
                thread.join()
            metrics.update(child_cpu=sum(c.cpu_times().user + c.cpu_times().system for c in children),
                           mode=workers, sent=pool.sent if pool else 0, received=pool.received if pool else 0,
                           validated=pool.validation if pool else 0, active=pool.matches if pool else 0)
            if any(c.children() for c in children):
                raise RuntimeError("Unexpected descendants")
        metrics.update(wall=time.perf_counter()-wall, cpu=time.process_time()-cpu,
                       write=parent.io_counters().write_bytes-initial_io)
        raw = json.loads(result.read_text(encoding="utf-8"))
    data = raw["metrics"]
    if (len(evidence) != 115 or data["all_saved_commands"] != 115 or data["slot_commands"] != 21
            or data["sporting_counts"]["total_matches_played"] != 458 or metrics["n"] != 458
            or metrics["active"] != (453 if workers > 1 else 0) or metrics["reused"] != 916):
        raise RuntimeError("Unexpected workload")
    for key in ("season1_wall_s", "total_wall_s", "audit_checkpoint_s", "cold_reopen_s", "slot_commands_s"):
        metrics[key] = data[key]
    return {"head": head, "reference": digest_identity(raw["identity"]), "digest": digest_identity(evidence),
            "metrics": metrics, "runner_before": before, "runner_after": safe_probe()}


def compare(rows):
    if [r["metrics"]["mode"] for r in rows] != [1, 4, 4, 1]:
        raise ValueError("Require one sequential A/B/B/A")
    for key in ("reference", "digest", "head"):
        if len({r[key] for r in rows}) != 1:
            raise ValueError(f"Different {key}")
    return assess_runner(rows)


if __name__ == "__main__":
    if sys.argv[1] == "compare":
        print(json.dumps(compare([json.loads(r) for r in Path(sys.argv[2]).read_text().splitlines()])))
    else:
        print(json.dumps(run(int(sys.argv[1]))))
