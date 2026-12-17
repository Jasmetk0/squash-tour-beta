"""Measure exact weekly canonical serialization on a disposable generated Run copy.

Use the Phase 10I generated 1,000-player S2W1 checkpoint (or update the
deliberate source allowlist when adding another generated benchmark fixture).
This does not accept a player's existing career as input.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import resource
import shutil
import sqlite3
import tempfile
import time
from contextlib import closing, nullcontext
from pathlib import Path
from unittest.mock import patch

GENERATED_SHA = "0ab804793b2309d1b3000bbb39478e91f7e0930d6793e78108274a5998c1b1ef"


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def measure(source, arm):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.api.gen2_admin import CalendarTourCommand
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    def baseline(_owner, value):
        # Both arms execute only a transition, not the GlobalSlot encoding path.
        return u_text(value.model_dump(mode="json"))

    def position(runtime):
        return runtime.head_id, runtime.head_root, runtime.cp_fp, runtime.tour_fingerprint

    def wire(value):
        return hashlib.sha256(u_text(value).encode()).hexdigest()

    operations = {}

    def timed(name, fn):
        wall, cpu = time.perf_counter(), time.thread_time()
        result = fn()
        operations[name] = {"wall_s": time.perf_counter() - wall, "thread_cpu_s": time.thread_time() - cpu}
        return result

    if source.is_symlink() or file_sha(source) != GENERATED_SHA:
        raise ValueError("This benchmark requires the exact generated Phase 10I S2W1 checkpoint")
    with tempfile.TemporaryDirectory(prefix="gen2-weekly-canonical-") as directory:
        path = Path(directory) / "synthetic.sqlite"
        shutil.copyfile(source, path)
        if file_sha(path) != GENERATED_SHA:
            raise ValueError("Generated source changed during copy")
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as sqlite:
            run = dict(sqlite.execute("SELECT key,value FROM l5_meta"))["run_id"]
            branch, = sqlite.execute("SELECT branch_id FROM l5_branches").fetchone()
        switch = patch.object(L5Runtime, "_canonical_text", baseline) if arm == "A" else nullcontext()
        with switch, closing(L5Store(path, run_id=run)) as store:
            def opened():
                return L5Runtime.open(store, run, branch, semantic=True)

            with closing(timed("cold_initial", opened)) as runtime:
                old = position(runtime)
                cmd = CalendarTourCommand(
                    action="transition", command_id="phase10j-perf-proof", expected_saved_head=runtime.head_id,
                    expected_checkpoint_fingerprint=runtime.cp_fp, expected_tour_fingerprint=runtime.tour_fingerprint,
                    seed=231, operator_label="Admin", audit_reason="Generated performance fixture",
                )
                preview = timed("preview", lambda: runtime.preview(cmd)[0])
                request = {
                    "command": cmd.model_dump(mode="json"),
                    "expected_preview_fingerprint": preview["preview_fingerprint"],
                    "explicit_confirmation": True,
                }
                result = timed("execute", lambda: runtime.execute(request))
                timed("save", lambda: runtime.save("phase10j-AB-controlled-save"))
                head = position(runtime)
            with closing(timed("cold_after", opened)) as after:
                if position(after) != head or head == old:
                    raise RuntimeError("Cold read did not return the exact new Saved position")
        if file_sha(source) != GENERATED_SHA:
            raise RuntimeError("Generated source was modified")
        return {
            "arm": arm, "source_sha": GENERATED_SHA, "preview_sha": wire(preview), "execute_sha": wire(result),
            "old": old, "head": head, "operations": operations, "sqlite_bytes": path.stat().st_size,
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("arm", choices=("A", "B"))
    args = parser.parse_args()
    print(json.dumps(measure(args.source, args.arm), sort_keys=True))


if __name__ == "__main__":
    main()
