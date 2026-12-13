"""Independent paired test harness. No changes to any checked-in builder or test data."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

import pytest

MODULES = {
    "tests/application/test_fifa_country_evidence_index.py": [
        "build_index",
        "index"
    ],
    "tests/application/test_fifa_structural_dimension_evidence.py": [
        "build_summary",
        "result"
    ],
    "tests/application/test_fifa_structural_features.py": [
        "build_features",
        "result"
    ],
    "tests/application/test_fifa_dimension_evidence_v2_review.py": [
        "build_review",
        "review"
    ],
    "tests/application/test_fifa_competition_outcome_review.py": [
        "build_review",
        "review"
    ],
    "tests/application/test_fifa_structural_features_heldout.py": [
        "build_audit",
        "audit"
    ]
}
ROOT = Path(os.environ["RUNNER_TEMP"]) / "results"
ROOT.mkdir(exist_ok=True)


def ast_check():
    count = assertions = 0
    for path, (builder, fixture) in MODULES.items():
        def definitions(arm):
            module = ast.parse((Path(arm) / path).read_text(encoding="utf-8"))
            return {f.name: f for f in module.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_")}

        old, new = definitions("baseline"), definitions("candidate")
        assert list(old) == list(new)
        for name, f in old.items():
            rewritten = new[name]
            count += 1
            assertions += sum(isinstance(n, ast.Assert) for n in ast.walk(f))
            if rewritten.args.args:
                assert [a.arg for a in rewritten.args.args] == [fixture]
                f.args = rewritten.args
                first = f.body[0]
                assert isinstance(first, ast.Assign)
                calls = [node for node in ast.walk(first) if isinstance(node, ast.Call)]
                assert len(calls) == 1 and ast.unparse(calls[0]) == builder + "()"
                if ast.unparse(first) == f"{fixture} = {builder}()":
                    f.body.pop(0)
                else:
                    f.body[0] = ast.parse(ast.unparse(first).replace(builder + "()", fixture)).body[0]
            assert ast.dump(f) == ast.dump(rewritten), name
    assert count == 44
    print("SAME_TEST_BODIES", count, assertions, flush=True)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def mutable_ids(item):
    if isinstance(item, dict):
        return {id(item)}.union(*(mutable_ids(x) for x in item.values()))
    if isinstance(item, (list, tuple)):
        ids = {id(item)} if isinstance(item, list) else set()
        return ids.union(*(mutable_ids(x) for x in item))
    return set()


class Probe:
    def __init__(self, arm):
        self.arm = arm
        self.calls = Counter()
        self.outcomes = {}
        self.hashes = {}
        self.copies = 0
        self.staged = {}

    def pytest_collection_finish(self, session):
        assert len(session.items) == 44
        seen = set()
        for item in session.items:
            path = item.nodeid.split("::")[0]
            if path in seen:
                continue
            seen.add(path)
            fn, _ = MODULES[path]
            original = getattr(item.module, fn)

            def observe(*, key=path, build=original):
                result = build()
                self.calls[key] += 1
                current = digest(result)
                assert self.hashes.setdefault(key, current) == current
                return result

            setattr(item.module, fn, observe)
        assert seen == set(MODULES)

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_call(self, item):
        if self.arm != "candidate":
            return
        path = item.nodeid.split("::")[0]
        builder, fixture = MODULES[path]
        if fixture not in item.funcargs:
            assert item.name == "test_competition_outcome_review_policy_is_fixed_and_non_authoring"
            return
        source = item.funcargs["_" + builder.removeprefix("build_") + "_source"]
        obj = item.funcargs[fixture]
        assert digest(obj) == self.hashes[path]
        assert obj == source and not mutable_ids(source).intersection(mutable_ids(obj))
        self.staged[item.nodeid] = (obj, source, self.hashes[path])
        self.copies += 1

    def pytest_runtest_teardown(self, item):
        if item.nodeid in self.staged:
            obj, source, fingerprint = self.staged.pop(item.nodeid)
            obj["__diagnostic_only"] = True
            assert digest(source) == fingerprint

    def pytest_runtest_logreport(self, report):
        assert report.outcome == "passed"
        self.outcomes.setdefault(report.nodeid, []).append(report.when)


def execute(arm):
    probe = Probe(arm)
    sys.path[:0] = ["src", "."]
    assert pytest.main(["-o", "addopts=", "-m", "pr_critical", "-v", "--durations=12", "--maxfail=1",
                        *MODULES.keys()], plugins=[probe]) == 0
    assert len(probe.outcomes) == 44
    assert all(value == ["setup", "call", "teardown"] for value in probe.outcomes.values())
    assert len(probe.hashes) == 6 and not probe.staged
    assert sum(probe.calls.values()) == (43 if arm == "baseline" else 6)
    assert probe.copies == (0 if arm == "baseline" else 43)
    payload = {"calls": probe.calls, "hashes": probe.hashes, "outcomes": probe.outcomes, "copies": probe.copies}
    (ROOT / f"{arm}.json").write_text(json.dumps(payload, indent=2))


def compare():
    ast_check()
    results = {}
    timings = {}
    for arm in ("candidate", "baseline"):
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=arm, text=True).strip()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.monotonic()
        subprocess.run([sys.executable, str(Path(__file__).resolve()), arm], cwd=arm, check=True)
        elapsed = time.monotonic() - started
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        results[arm] = json.loads((ROOT / f"{arm}.json").read_text())
        timings[arm] = {"sha": sha, "wall": elapsed, "cpu": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                        "calls": sum(results[arm]["calls"].values()), "isolated_copies": results[arm]["copies"]}
        print("MEASURED", arm, json.dumps(timings[arm]), flush=True)
    for k in ("outcomes", "hashes"):
        assert results["baseline"][k] == results["candidate"][k]
    payload = {"measurements": timings, "reduction_pct": 100 * (1 - timings["candidate"]["wall"] / timings["baseline"]["wall"]),
               "equal_report_hashes": results["candidate"]["hashes"], "phases": digest(results["candidate"]["outcomes"])}
    print("VERIFIED", json.dumps(payload), flush=True)
    (ROOT / "summary.json").write_text(json.dumps(payload, indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        execute(sys.argv[1])
    else:
        compare()
