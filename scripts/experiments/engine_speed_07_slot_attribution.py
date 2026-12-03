"""Experiment H4: phase attribution of real global-slot preparation."""
from __future__ import annotations

import json
from pathlib import Path
import sys

from engine_speed_07_context_attribution import Trace, self_test
import engine_speed_07_step_attribution as base


def detail(value):
    slot, impact = value
    return {"slot": slot.number, "snapshot": impact["snapshot_fingerprint"],
            "selected": impact["selected_match_ids"], "action": impact["action"],
            "completed": impact["completed"], "remaining": impact["remaining"]}


def main():
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        return
    root = Path(sys.argv[sys.argv.index("--root") + 1])
    repo = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(repo / "src"), str(repo)]
    from beta_engine.application import calendar_global_slot_service as slots
    from beta_engine.application import native_full_simulation as native
    from beta_engine.application import full_simulation_tasks as tasks
    from beta_engine.application.calendar_tour_service import CalendarTourService as Tour
    trace = Trace()
    Driver = native.NativeFullSimulationDriver
    targets = [
        (Driver, "_read_prepared_step", "read_prepared", None),
        (Driver, "_install_calendar_step", "install_calendar", None),
        (Driver, "_simulate_full_path", "full_path", None),
        (Tour, "_prepare_from_context", "prepare_tour", None),
        (Tour, "_apply", "apply_tour", None),
        (Tour, "_verify_installed", "verify_installed", None),
        (Tour, "_context", "tour_context", None),
        (slots, "prepare_global_slot", "prepare_global_slot", detail),
        (slots, "apply_global_slot", "apply_global_slot", None),
        (slots, "freeze_slot", "freeze_slot", None),
        (slots, "accept_slot", "accept_slot", None),
    ]
    for owner, name, label, classify in targets:
        setattr(owner, name, trace.wrap(label, getattr(owner, name), classify))
    tasks.FullSimulationTaskWorker._execute = trace.worker(tasks.FullSimulationTaskWorker._execute)
    base.main()
    report = json.loads((root / "report.json").read_text())
    if not report["passed"] or trace.next_id != report["worker_invocations"]:
        raise RuntimeError("incomplete worker profile")
    for label, old in (("prepare_global_slot", "prepare_global_slot"),
                       ("prepare_tour", "_prepare_from_context"),
                       ("apply_tour", "_apply"),
                       ("tour_context", "_context")):
        actual = sum(r["label"] == label for r in trace.records)
        expected = report["worker_calls"].get(old, 0)
        if actual != expected:
            raise RuntimeError(f"incomplete {label}: {actual} != {expected}")
    prepared = [r for r in trace.records if r["label"] == "prepare_global_slot"]
    if not prepared or any(r["outcome"] != "ok" for r in prepared):
        raise RuntimeError("expected successful actual slot preparation")
    groups = {}
    for r in prepared:
        d = r["detail"]
        key = (r["invocation"], d["slot"], d["snapshot"], d["action"],
               tuple(d["selected"]), d["completed"], d["remaining"])
        groups.setdefault(key, []).append(r)
    by_path = {}
    for r in trace.records:
        key = "/".join(r["path"])
        group = by_path.setdefault(key, {"calls": 0, "wall_s": 0.0, "cpu_s": 0.0,
                                        "self_wall_s": 0.0})
        group["calls"] += 1
        for field in ("wall_s", "cpu_s", "self_wall_s"):
            group[field] += r[field]
    # Matching public impact alone does not authenticate all inputs; this is
    # an upper bound on repeated work, not permission to reuse results.
    repeated = sum(r["wall_s"] for g in groups.values() for r in g[1:])
    result = {"source_tree": report["production_source_tree"],
              "worker_wall_s": report["worker_wall_seconds"],
              "prepare_calls": len(prepared),
              "matching_impact_groups": list(groups.values()),
              "repeated_impact_wall_s": repeated,
              "repeated_impact_fraction": repeated / report["worker_wall_seconds"],
              "by_path": by_path, "records": trace.records}
    (root / "slot-attribution.json").write_text(json.dumps(result, indent=2))
    print("H4_SLOTS", json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
