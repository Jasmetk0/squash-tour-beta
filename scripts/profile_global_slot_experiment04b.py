"""Experiment 04B: sample actual Tour endpoint CPU on unmodified baseline.

Uses the repository's existing Linux per-thread CPU sampler. The original
HTTP/SQLite acceptance scenario and its assertions are unchanged. Only the
test-call phase is profiled, not the database preparation.
"""
from collections import Counter
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
from unittest.mock import patch

ROUTES = ("inspect", "preview", "execute", "save")


def summarize(records):
    output = {}
    for route in ROUTES:
        items = [profile for name, profile in records if name == route]
        categories, functions, replay = Counter(), Counter(), Counter()
        for profile in items:
            categories.update(profile["exclusive_cpu_s"])
            for row in profile["top_exclusive_functions"]:
                key = (row["file"], row["line"], row["function"])
                functions[key] += row["cpu_s"]
            for key, row in profile["replay_entry_cpu_s"].items():
                replay[key] += row["inclusive_cpu_s"]
        total = sum(p["exclusive_total_cpu_s"] for p in items)
        output[route] = {
            "requests": len(items),
            "cpu_s": total,
            "samples": sum(p["cpu_sample_count"] for p in items),
            "exclusive_categories_s": dict(categories),
            "inclusive_replay_s": dict(replay),
            # Existing sampler emits only top 12 functions per request.
            # Sum of reported functions is a lower bound, not a full profile.
            "top_functions_lower_bound": [
                {"file": f, "line": line, "function": name, "cpu_s": seconds}
                for (f, line, name), seconds in functions.most_common(15)
            ],
        }
        assert abs(sum(categories.values()) - total) <= 1e-6 * max(1, len(items))
    return output


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    import pytest
    from scripts.profile_native_week_ab import profile_endpoints
    from tests.api.test_saved_revision_history_api import ApiServer

    # Assert production src is bit-for-bit baseline; do not profile FIFO variant.
    baseline = "be945627247998984b065050d9f473dd9bd172cd"
    git = lambda *args: subprocess.check_output(
        ["git", *args], cwd=root, text=True).strip()
    # CI's checkout may be a merge commit and shallow; the source tree is
    # compared to a pre-recorded immutable Git tree ID, not a moving ref.
    expected_src = "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989"
    assert git("rev-parse", "HEAD:src") == expected_src
    assert not git("status", "--porcelain", "--untracked-files=no", "--", "src")
    os.environ["GITHUB_EVENT_NAME"] = "experiment04_profile_acceptance"
    os.environ["GLOBAL_SLOT_CALENDAR"] = "52"
    os.environ.pop("GLOBAL_SLOT_PREPARED_DATABASE", None)
    batches = []
    phase = "setup"
    times = {}

    class Plugin:
        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_setup(self, item):
            nonlocal phase
            phase = "setup"
            started = time.perf_counter(), time.process_time()
            yield
            times["setup"] = [time.perf_counter()-started[0], time.process_time()-started[1]]

        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_call(self, item):
            nonlocal phase
            phase = "call"
            started = time.perf_counter(), time.process_time()
            yield
            times["call"] = [time.perf_counter()-started[0], time.process_time()-started[1]]

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_teardown(self, item, nextitem):
            nonlocal phase
            phase = "teardown"

    original = ApiServer.__enter__

    def profiled_enter(server):
        if phase == "call":
            batches.append(profile_endpoints(server.app))
        return original(server)

    with patch.object(ApiServer, "__enter__", profiled_enter):
        status = pytest.main([
            "-q", "-s", "--maxfail=1",
            str(root / "tests/api/test_calendar_global_slots.py") +
            "::test_real_overlapping_slots_save_restart_and_points",
        ], plugins=[Plugin()])
    records = [row for batch in batches for row in batch]
    report = {
        "status": int(status), "baseline": baseline, "checkout": git("rev-parse", "HEAD"),
        "src_tree": expected_src, "python": sys.version, "profiled_servers": len(batches),
        "times_wall_cpu_s": times, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "routes": summarize(records),
    }
    print("EXPERIMENT04B_CPU_PROFILE " + json.dumps(report, sort_keys=True), flush=True)
    if status != 0:
        raise SystemExit(int(status))
    assert len(batches) == 2, len(batches)
    assert all(r["requests"] > 0 and r["samples"] > 0 for r in report["routes"].values())


if __name__ == "__main__":
    main()
