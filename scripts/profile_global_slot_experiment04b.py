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


def attribute_hot_leaves(samples, start_ns, end_ns):
    """Exclusive sampled leaf CPU grouped by the first three engine callers.

    Use the original sampler's interval accounting. Do not double charge an
    interval to several callers; a path is a single bucket. Missing engine
    frames stay explicitly unattributed to an engine owner.
    """
    totals = Counter()
    previous = start_ns
    for stamp, stack in samples:
        if stamp <= previous or stamp > end_ns:
            continue
        elapsed = stamp - previous
        previous = stamp
        if not stack:
            continue
        file, line, name = stack[0]
        if (Path(file).name, name) not in {
            ("encoder.py", "iterencode"), ("decoder.py", "raw_decode"),
            ("copy.py", "deepcopy"), ("copy.py", "_deepcopy_dict"),
        }:
            continue
        owners = [
            f"{f.rsplit('/beta_engine/', 1)[-1]}:{n}:{fn}"
            for f, n, fn in stack[1:] if "/beta_engine/" in f
        ][:3]
        key = (f"{Path(file).name}:{name}", " <- ".join(owners) or "<no engine frame>")
        totals[key] += elapsed
    return [{"leaf": leaf, "owners": owners, "cpu_ns": ns}
            for (leaf, owners), ns in totals.most_common()]


def check_attribution():
    encoder = ("/usr/lib/python3.11/json/encoder.py", 205, "iterencode")
    owner = ("/repo/src/beta_engine/domain/run_packages.py", 17, "canonical_hash")
    caller = ("/repo/src/beta_engine/domain/example.py", 9, "compute")
    other = ("/usr/lib/python3.11/copy.py", 128, "deepcopy")
    # Include a stale sample, an empty stack, an out-of-window sample,
    # and a leaf with no engine frame. Last unsampled interval stays out.
    rows = attribute_hot_leaves([
        (12, [encoder, owner, caller]), (12, [other]),
        (17, []), (20, [other]), (25, [encoder, owner, caller]),
        (31, [encoder]),
    ], 10, 30)
    assert rows == [
        {"leaf": "encoder.py:iterencode",
         "owners": "domain/run_packages.py:17:canonical_hash <- domain/example.py:9:compute",
         "cpu_ns": 7},
        {"leaf": "copy.py:deepcopy", "owners": "<no engine frame>", "cpu_ns": 3},
    ], rows


def summarize(records):
    output = {}
    for route in ROUTES:
        items = [profile for name, profile in records if name == route]
        categories, functions, replay, hot = Counter(), Counter(), Counter(), Counter()
        for profile in items:
            categories.update(profile["exclusive_cpu_s"])
            for row in profile["top_exclusive_functions"]:
                key = (row["file"], row["line"], row["function"])
                functions[key] += row["cpu_s"]
            for row in profile.get("hot_leaf_owners", ()):
                hot[(row["leaf"], row["owners"])] += row["cpu_ns"]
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
            "hot_leaf_owner_totals_s": {leaf: sum(ns for (k, _), ns in hot.items() if k == leaf) / 1e9
                                         for leaf in sorted({k for k, _ in hot})},
            "hot_leaf_owners": [
                {"leaf": leaf, "owners": owners, "cpu_s": ns / 1e9}
                for (leaf, owners), ns in hot.most_common(24)
            ],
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
    from scripts import profile_native_week_ab as sampler
    check_attribution()
    original_summary = sampler.summarize_cpu_samples

    def summary_with_owners(samples, start_ns, end_ns):
        report = original_summary(samples, start_ns, end_ns)
        report['hot_leaf_owners'] = attribute_hot_leaves(samples, start_ns, end_ns)
        return report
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
            batches.append(sampler.profile_endpoints(server.app))
        return original(server)

    with patch.object(ApiServer, "__enter__", profiled_enter), patch.object(
            sampler, "summarize_cpu_samples", summary_with_owners):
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
    assert sum(r["hot_leaf_owner_totals_s"].get("encoder.py:iterencode", 0)
               for r in report["routes"].values()) > 0


if __name__ == "__main__":
    main()
