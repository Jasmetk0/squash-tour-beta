"""Experiment H2b: existing real regression cases with exact B call site installed."""
from __future__ import annotations

import functools
import json
from pathlib import Path
import sys
import threading

from engine_speed_07_checkpoint_ab import install


NODES = [
    "tests/api/test_native_full_simulation_prepared_step.py::test_prepared_step_equals_original_path_bytes_with_half_the_authentication",
    "tests/api/test_native_full_simulation_prepared_step.py::test_commit_between_read_and_write_takes_the_original_path",
    "tests/api/test_native_full_simulation_prepared_step.py::test_prepared_child_requires_the_same_head_draft_and_parent_bytes",
    "tests/api/test_native_full_simulation_prepared_step.py::test_working_draft_change_between_phases_is_never_overwritten",
    "tests/api/test_native_full_simulation_prepared_step.py::test_pause_between_read_and_write_then_continue",
    "tests/api/test_native_full_simulation_prepared_step.py::test_original_progress_reuses_only_exact_tour_and_receipt_inputs",
    "tests/api/test_native_full_simulation_prepared_step.py::test_lease_expiry_between_read_and_write_writes_nothing",
    "tests/api/test_native_full_simulation_prepared_step.py::test_pending_child_from_original_path_recovers_by_exact_retry",
    "tests/api/test_native_full_simulation_tasks.py::test_native_task_real_transition_save_target_restart_and_original_replay",
    "tests/api/test_native_full_simulation_tasks.py::test_native_child_rollback_commit_crash_exact_recovery_and_stale_concurrent_worker",
    "tests/api/test_native_full_simulation_tasks.py::test_native_season_review_and_safe_pause_survive_restart_without_automatic_approval"
]


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: script <report directory>")
    root = Path(sys.argv[1]).resolve()
    root.mkdir(parents=True, exist_ok=False)
    repo = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(repo / "src"), str(repo)]
    from beta_engine.application import native_full_simulation as native
    from beta_engine.application.calendar_tour_service import CalendarTourService
    import pytest
    install(native)
    original = CalendarTourService._transition_blockers
    counts = {"native_supplied": 0, "native_missing": 0}
    lock = threading.Lock()

    @functools.wraps(original)
    def observe(*args, **kwargs):
        # The exact candidate calls the same static helper; assert that
        # targeted tests really exercised B rather than the unchanged path.
        if sys._getframe(1).f_code is native._native_context.__code__:
            with lock:
                key = "native_supplied" if kwargs.get("_checkpoint_fingerprint") is not None else "native_missing"
                counts[key] += 1
        return original(*args, **kwargs)

    CalendarTourService._transition_blockers = staticmethod(observe)
    rc = pytest.main([*NODES, "-vv", "--maxfail=1", "--durations=10",
                      "--junitxml=" + str(root / "junit.xml")])
    result = {"pytest_exit_code": int(rc), "selected_test_nodes": NODES, **counts}
    (root / "h2b-regression.json").write_text(json.dumps(result, indent=2))
    print("H2B_REGRESSION", json.dumps(result, sort_keys=True), flush=True)
    if rc or not counts["native_supplied"] or counts["native_missing"]:
        raise SystemExit(int(rc) or 1)


if __name__ == "__main__":
    main()
