"""Profile exclusive wall/CPU costs inside Saved native slot commands.

Run only on newly generated disposable reference inputs. The underlying
benchmark owns its temporary database; never open a user's career here.
Use one slot worker so parent-process CPU has an unambiguous scope.
This instrumented breakdown is diagnostic, not an uninstrumented speed benchmark.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import ExitStack, contextmanager
from functools import wraps
import json
import os
import time
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench


class ExclusiveTimes:
    """One synchronous call stack. Child inclusive time belongs only to the child."""

    def __init__(self, *, wall=time.perf_counter, cpu=time.process_time):
        self.wall, self.cpu = wall, cpu
        self.stack = []
        self.rows = defaultdict(lambda: {"wall_s": 0.0, "cpu_s": 0.0, "calls": 0})
        self.root_wall = self.root_cpu = 0.0
        self.commands = 0
        self.enabled = False

    @contextmanager
    def measure(self, label):
        if not self.enabled:
            yield
            return
        started = (self.wall(), self.cpu())
        frame = [0.0, 0.0]
        self.stack.append(frame)
        try:
            yield
        finally:
            elapsed = (self.wall() - started[0], self.cpu() - started[1])
            assert self.stack.pop() is frame
            row = self.rows[label]
            row["wall_s"] += elapsed[0] - frame[0]
            row["cpu_s"] += elapsed[1] - frame[1]
            row["calls"] += 1
            if self.stack:
                parent = self.stack[-1]
                parent[0] += elapsed[0]
                parent[1] += elapsed[1]
            else:
                self.root_wall += elapsed[0]
                self.root_cpu += elapsed[1]
                self.commands += 1

    def wrap(self, label, fn):
        @wraps(fn)
        def timed(*args, **kwargs):
            with self.measure(label):
                return fn(*args, **kwargs)
        return timed

    def report(self):
        if self.stack:
            raise RuntimeError("Cannot report while a measured call is active")
        # No double counting: the sum of *exclusive* categories partitions the
        # instrumented root command interval, including unattributed overhead.
        for key, expected in (("wall_s", self.root_wall), ("cpu_s", self.root_cpu)):
            observed = sum(row[key] for row in self.rows.values())
            if abs(observed - expected) > max(1e-6, abs(expected) * 1e-8):
                raise RuntimeError(f"Exclusive timings do not reconcile: {key}")
        return {"commands": self.commands, "total_wall_s": self.root_wall,
                "total_cpu_s": self.root_cpu,
                "exclusive": dict(sorted(self.rows.items(), key=lambda item: -item[1]["wall_s"]))}


@contextmanager
def observe_slots():
    from beta_engine.application import calendar_global_slot_service as service
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2 import slot_encoding
    from beta_engine.experiment_gen2.slot_encoding import SlotEncoding

    profiler = ExclusiveTimes()
    former = bench._exec_and_save

    @wraps(former)
    def by_action(rt, action, command_id, **kwargs):
        if action != "next-slot":
            return former(rt, action, command_id, **kwargs)
        if profiler.enabled:
            raise RuntimeError("Unexpected nested benchmark command")
        profiler.enabled = True
        try:
            with profiler.measure("slot other (command, wrapper, uninstrumented)"):
                return former(rt, action, command_id, **kwargs)
        finally:
            profiler.enabled = False

    # These are exclusive measurements: e.g. match simulation is not counted
    # again within accept_slot, Execute, or the encompassing slot command.
    points = (
        (L5Runtime, "preview_payload", "preview other"),
        (L5Runtime, "execute", "execute other"),
        (L5Runtime, "save", "Save other and transaction"),
        (service, "prepare_global_slot", "prepare slot other"),
        (service, "freeze_slot", "freeze slot wrapper"),
        (slots, "freeze_slot", "freeze slot wrapper"),
        (slots, "_freeze_slot", "freeze slot construction"),
        (slots, "next_schedule", "next schedule"),
        (slots, "_validated_slot_json", "frozen slot validation"),
        (service, "apply_global_slot", "apply slot / projection other"),
        (slots, "accept_slot", "accept slot other"),
        (service, "accept_slot", "accept slot other"),
        (slots, "_prepare_match_inputs", "match input construction"),
        (slots, "_simulate_slot_match", "MatchEngine / result computation"),
        (slots, "_finalize_slot_match", "match model validation other"),
        (slots, "continuation_effects", "continuation effects"),
        (slots, "native_projection_builder", "native projection builder setup"),
        (slots, "completed_tournaments", "completed tournament projection"),
        (L5Runtime, "_validate_tour", "Tour window validation"),
        (L5Runtime, "_increment", "increment other"),
        (L5Runtime, "_accept", "accept draft other"),
        (L5Runtime, "_sync_lists", "window manifests other"),
        (L5Runtime, "_canonical_text", "canonical encoding other"),
        (SlotEncoding, "compose", "slot encoding reuse other"),
        (SlotEncoding, "capture", "capture canonical result evidence other"),
        (slot_encoding, "_object_parts", "canonical field block encoding"),
        (slot_encoding, "_current", "exact mutable-value guard"),
        (slot_encoding, "_authenticates", "result digest authentication"),
        (L5Runtime, "_event_text", "checkpoint event encoding other"),
        (L5Runtime, "_verify_slot_encoding", "checkpoint/ledger encoding guard other"),
        (L5Runtime, "cp_fingerprint", "checkpoint fingerprint other"),
        (L5Runtime, "tour_fingerprint_of", "Tour fingerprint"),
        (L5Runtime, "_journal", "draft journal"),
        (L5Runtime, "_prune_scope", "private projection pruning"),
        (L5Runtime, "_save_parts", "Save manifests other"),
        (_Sink, "flush", "staged blob flush other"),
        (L5Store, "put_blob", "compress and write blob"),
        (L5Store, "_inflate", "inflate and authenticate blob"),
    )
    with ExitStack() as stack:
        stack.enter_context(patch.object(bench, "_exec_and_save", by_action))
        for owner, name, label in points:
            stack.enter_context(patch.object(owner, name, profiler.wrap(label, getattr(owner, name))))
        slot_property = slots.GlobalSlot.snapshot_fingerprint
        stack.enter_context(patch.object(slots.GlobalSlot, "snapshot_fingerprint", property(
            profiler.wrap("slot snapshot fingerprint", slot_property.fget),
            slot_property.fset, slot_property.fdel, slot_property.__doc__,
        )))
        yield profiler


def require_native_evidence(serialization):
    """Reject silent Python fallback and a run that never used slot reuse."""
    fields = ("calls", "bytes", "composed_slots", "reused_results")
    missing = [key for key in fields if type(serialization.get(key)) is not int
               or serialization[key] <= 0]
    if missing:
        raise RuntimeError("Missing compiled/native slot evidence: " + ", ".join(missing))
    return {key: serialization[key] for key in fields}


def configure_profile_runtime():
    """Only invoked at run time, never when importing diagnostic helpers."""
    for name, required in (
        ("SQUASH_GEN2_SLOT_WORKERS", "1"),
        ("BETA_ENGINE_MATCH_WORKERS", "0"),
        ("SQUASH_GEN2_CPP_CANONICAL", "on"),
        ("SQUASH_GEN2_SERIAL_RESULT_BYTES", "1"),
    ):
        if os.environ.get(name, required) != required:
            raise ValueError(f"{name} must be {required} for this profile")
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.native_encoding import _load
    writer = _load()
    if writer is None or writer(True) != b"true":
        raise RuntimeError("Compiled canonical writer unavailable; build it before profiling")


def run_profile(*, players, target_ordinal, seed=2030001):
    configure_profile_runtime()
    with observe_slots() as profiler:
        report = bench.run_benchmark(
            players=players, seed=seed, planned_seasons=2,
            target_ordinal=target_ordinal, verify_reopen_restore=False,
            verbose=True,
        )
    profile = profiler.report()
    evidence = require_native_evidence(report["serialization"])
    counts = report["sporting_counts"]
    slots = sum(week["slots"] for week in report["weeks"])
    if slots != profile["commands"] or slots == 0:
        raise RuntimeError("No complete measured slot commands or slot count mismatch")
    return {
        "config": report["config"], "profile": profile,
        "native_evidence": evidence,
        "serialization": report["serialization"],
        "instrumented": True,
        "scope": "exclusive main-process native next-slot command; excludes outer slot inspection, other actions, cold reopen and Restore",
        "timing_note": "Includes instrumentation overhead; use ABBA separately for runtime comparisons.",
        "totals": report["totals"], "phase_timers": report["phase_timers"],
        "integrity": report["integrity"], "sporting_counts": counts,
        "saved_state_digest": report["saved_state_digest"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, default=1040)
    parser.add_argument("--target-ordinal", type=int, default=70)
    parser.add_argument("--seed", type=int, default=2030001)
    args = parser.parse_args()
    print("SLOT_PROFILE_RESULT", json.dumps(run_profile(
        players=args.players, target_ordinal=args.target_ordinal, seed=args.seed
    ), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
