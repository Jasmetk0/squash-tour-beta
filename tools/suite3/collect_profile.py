"""Profile full PR collection and audit possible placement without excluding tests."""
from collections import Counter
import cProfile
import hashlib
import json
import os
from pathlib import Path
import pstats
import subprocess
import sys
import time

import pytest

OUT = Path(os.environ["RUNNER_TEMP"]) / "results"
OUT.mkdir(exist_ok=True)
CLOSURE = "tests/api/test_calendar_native_tournament_result_closure_flow.py"
GEN_TWO = "tests/api/test_gen2_internal.py"
PAIR = {CLOSURE + "::test_close_native_eight_results_from_signed_saved_player_history[" + n + "]" for n in ("52", "80")}


def fingerprint(nodes):
    return hashlib.sha256(json.dumps(nodes, separators=(",", ":")).encode()).hexdigest()


class Audit:
    def __init__(self, mode):
        self.mode = mode
        self.report = {"mode": mode}
        self.profiler = cProfile.Profile() if mode == "profile" else None

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection(self):
        started = time.monotonic()
        if self.profiler:
            self.profiler.enable()
        try:
            return (yield)
        finally:
            if self.profiler:
                self.profiler.disable()
            self.report["collection_wall"] = time.monotonic() - started

    @pytest.hookimpl(trylast=True)
    def pytest_collection_finish(self, session):
        from tools.run_pr_critical_shard import assign_modules, shared_consumers

        weights = json.loads(Path("tools/fast_ci_observed_module_seconds.json").read_text())["measurements"]
        consumers = shared_consumers(session.items)
        nodes = [item.nodeid for item in session.items]
        self.report["nodes"] = nodes
        self.report["n"] = len(nodes)
        self.report["ordered_sha256"] = fingerprint(nodes)
        self.report["groups"] = {name: sorted(group) for name, group in consumers.items()}
        assert len(nodes) == len(set(nodes))
        hits = [item for item in session.items if item.nodeid.split("::")[0] == CLOSURE]
        assert {it.nodeid for it in hits} == PAIR
        self.report["width_fixtures"] = [sorted(it.fixturenames) for it in hits]
        self.report["width_parameters"] = [it.callspec.params["width"] for it in hits]
        self.report["layouts"] = {}
        for layout in ("current", "calibrated", "split"):
            costs = dict(weights)
            if layout != "current":
                # Approximate single-run cost from the previous isolated W52 shard.
                # This is a placement experiment, never a production duration.
                costs[GEN_TWO] = (3, 45.508)
            def unit(node):
                if layout == "split" and node in PAIR:
                    costs[node] = (1, weights[CLOSURE][1] / 2)
                    return node
                return node.split("::")[0]
            key = {node: unit(node) for node in nodes}
            modules = Counter(key.values())
            allocation = assign_modules(modules, 13, measured=costs, consumers=consumers)
            owner = {module: i for i, group in enumerate(allocation) for module in group}
            assert len(owner) == sum(map(len, allocation)) == len(modules)
            shards = [[node for node in nodes if owner[key[node]] == i] for i in range(13)]
            assert Counter(x for group in shards for x in group) == Counter(nodes)
            self.report["layouts"][layout] = {
                "counts": list(map(len, shards)),
                "coverage": fingerprint(sorted(node for group in shards for node in group)),
                "shared_seed_jobs": sorted({owner[m] for m in consumers["prepared_slots"]}),
                "width_jobs": sorted({owner[key[node]] for node in PAIR}),
            }

    def write(self):
        if self.profiler:
            stats = pstats.Stats(self.profiler)
            groups = Counter()
            for (file, line, name), (primitive, calls, own, cumulative, _) in stats.stats.items():
                group = next((token for token in ("_pytest/assertion/rewrite", "ast.py", "inspect.py",
                    "_pytest/fixtures", "_pytest/python", "pydantic", "sqlalchemy", "/tests/", "/src/",
                    "importlib", "pathlib") if token in file), "remaining")
                groups[group] += own
            self.report["profile_seconds_self_only"] = groups
            top = sorted(stats.stats.items(), key=lambda row: row[1][2], reverse=True)[:12]
            self.report["top_own"] = [[Path(file).name, line, name, calls, own] for (file, line, name), (_, calls, own, _, _) in top]
        (OUT / f"{self.mode}.json").write_text(json.dumps(self.report))


def probe(mode):
    sys.path[:0] = ["src", "."]
    audit = Audit(mode)
    assert pytest.main(["-o", "addopts=", "-m", "pr_critical", "--maxfail=1",
                        "--durations=10", "--collect-only", "-qq"], plugins=[audit]) == 0
    audit.write()


def main():
    reports = {}
    for mode, checkout in (("current", "current"), ("candidate", "candidate"), ("warm", "candidate"),
                           ("profile", "profile"), ("inspector", "inspector")):
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), mode],
                                cwd=checkout, env={**os.environ, "GITHUB_EVENT_NAME": "pull_request"},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode:
            print(result.stdout[-4500:])
            result.check_returncode()
        data = json.loads((OUT / f"{mode}.json").read_text())
        reports[mode] = data.pop("nodes")
        print("COLLECTED", json.dumps(data), flush=True)
    assert len(reports["current"]) == 5106
    for mode in ("candidate", "warm", "profile"):
        assert reports[mode] == reports["current"]
    assert [n for n in reports["inspector"] if n not in reports["current"]] == [
        "tests/api/test_gen2_closed_editions.py::test_closed_prefix_checks_order_and_skips_payloads_on_a_warm_hit"
    ]
    assert [n for n in reports["inspector"] if n in reports["current"]] == reports["current"]
    print("ALL_SELECTIONS_VERIFIED")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        probe(sys.argv[1])
    else:
        main()
