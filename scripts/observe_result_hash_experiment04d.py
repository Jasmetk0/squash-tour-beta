"""04D: observe repeated exact tournament-result hashes in real replay.

Observation only; never returns a cached result or changes a fingerprint.
The scope-local index contains digests/lengths, not payloads or model references.
"""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
from unittest.mock import patch


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    import pytest
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain.run_packages import canonical_hash

    assert subprocess.check_output(["git", "rev-parse", "HEAD:src"], cwd=root,
                                   text=True).strip() == "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989"
    assert not subprocess.check_output(["git", "status", "--porcelain",
                                       "--untracked-files=no", "--", "src"], cwd=root, text=True).strip()
    os.environ["GITHUB_EVENT_NAME"] = "experiment04d_acceptance"
    os.environ["GLOBAL_SLOT_CALENDAR"] = "52"
    os.environ.pop("GLOBAL_SLOT_PREPARED_DATABASE", None)

    original = slots._incremental_result_fingerprint
    counts = {"setup": Counter(), "call": Counter(), "teardown": Counter()}
    phase = "setup"
    times = {}

    def observe(value, scope, sporting):
        # Record the baseline computation before any observer work.
        start = time.thread_time_ns()
        fingerprint = original(value, scope, sporting)
        elapsed = time.thread_time_ns() - start
        if fingerprint is None:
            return fingerprint
        stats = counts[phase]
        stats["calls"] += 1
        stats["cpu_ns"] += elapsed
        stats["sporting_calls" if sporting else "full_calls"] += 1
        # The digest is the original computed hash, not a declared one.
        # Compare only within the original private replay scope. Different
        # objects can have the same digest, but no equality/reuse is assumed.
        index = scope.setdefault("_experiment04d_observation", {})
        key = (sporting, fingerprint)
        if key in index:
            stats["repeat_digest_calls"] += 1
            stats["repeat_digest_cpu_ns"] += elapsed
        else:
            stats["first_digest_calls"] += 1
        # Count actual model identity hits among incremental calls, without
        # treating id reuse as equality: only compare an object held by the
        # baseline fingerprint memo.
        if any(entry[0] is value for entry in scope["fingerprints"].values()):
            stats["already_memoized_model_other_mode"] += 1
        # Bound diagnostic memory even in a larger unexpected scenario.
        index[key] = True
        if len(index) > 1024:
            index.pop(next(iter(index)))
            stats["observer_evictions"] += 1
        # Independently confirm the incremental output against ordinary full
        # canonical bytes for every observed call. No return substitution.
        body = value.model_dump(mode="json")
        if sporting:
            body.pop("prepared_awards", None)
        assert canonical_hash(body) == fingerprint
        stats["verified"] += 1
        return fingerprint

    class Plugin:
        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_setup(self, item):
            nonlocal phase
            phase = "setup"
            start = time.perf_counter(), time.process_time()
            yield
            times["setup"] = [time.perf_counter()-start[0], time.process_time()-start[1]]

        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_call(self, item):
            nonlocal phase
            phase = "call"
            start = time.perf_counter(), time.process_time()
            yield
            times["call"] = [time.perf_counter()-start[0], time.process_time()-start[1]]

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_teardown(self, item, nextitem):
            nonlocal phase
            phase = "teardown"

    with patch.object(slots, "_incremental_result_fingerprint", observe):
        status = pytest.main([
            "-q", "-s", "--maxfail=1",
            str(root / "tests/api/test_calendar_global_slots.py") +
            "::test_real_overlapping_slots_save_restart_and_points",
        ], plugins=[Plugin()])
    report = {"status": int(status), "phases": {k: dict(v) for k, v in counts.items()},
              "times_wall_cpu_s": times, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()}
    print("EXPERIMENT04D_RESULT_HASH_OBSERVATION " + json.dumps(report, sort_keys=True), flush=True)
    if status != 0:
        raise SystemExit(int(status))
    assert counts["call"]["calls"] > 0
    assert all(v["calls"] == v["verified"] for v in counts.values())


if __name__ == "__main__":
    main()
