"""Opt-in local parity proof for a small Fast CI review cohort; not a CI receipt."""

from __future__ import annotations

import argparse
import json
import os
import struct
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter

import pytest

from tools.fast_ci_scoped_plan import (
    ScopedPartition,
    checked_module_paths,
    collection_digest,
    context,
    digest,
    encoded,
    module_path,
    outside_checkout,
    tracked_modules,
)
from tools.pytest_telemetry import require_seed, skip_reason
from tools.verify_critical_matrix import validate_report

SCHEMA = 1
MODULE = "tools.prove_fast_ci_scoped_semantics"


def semantic_value(value, depth=0):
    """Fingerprint depth-bounded, structurally understood values; never fall back to repr."""
    cls = type(value)
    if depth > 12:
        raise ValueError("Scoped semantic proof does not support deeply nested values")
    typed = cls.__name__
    if cls in (type(None), bool, int, str):
        return [typed, value]
    if cls is float:
        # Distinguish -0/+0 and all IEEE-754 encodings without JSON NaN.
        return [typed, struct.pack("!d", value).hex()]
    if cls is bytes:
        return [typed, value.hex()]
    if cls in (tuple, list):
        return [typed, [semantic_value(v, depth + 1) for v in value]]
    if cls is pytest.ParameterSet:
        return ["pytest.ParameterSet", *[semantic_value(v, depth + 1)
                                         for v in (value.values, value.marks, value.id)]]
    if cls is pytest.MarkDecorator:
        return ["pytest.MarkDecorator", semantic_value(value.mark, depth + 1)]
    if cls is pytest.Mark:
        return ["pytest.Mark", value.name, semantic_value(value.args, depth + 1),
                semantic_value(value.kwargs, depth + 1)]
    if cls is dict:
        # Iteration order is visible to tests/fixtures.
        return [typed, [[semantic_value(k, depth + 1), semantic_value(v, depth + 1)]
                        for k, v in value.items()]]
    raise ValueError(
        f"Unsupported scoped semantic value type: {cls.__module__}.{cls.__qualname__}"
    )


def semantic_digest(items):
    rows = []
    for item in items:
        names = list(item.fixturenames)
        require_seed(item.nodeid, names)
        definitions = item._fixtureinfo.name2fixturedefs
        providers = [[name, [
            [owner.baseid, owner.scope, owner.func.__module__, owner.func.__qualname__,
             list(owner.argnames), semantic_value(owner.params)]
            for owner in definitions.get(name, ())
        ]] for name in names]
        marks = [[mark.name, semantic_value(mark.args), semantic_value(mark.kwargs)]
                 for mark in item.iter_markers()]
        call = getattr(item, "callspec", None)
        parameters = None if call is None else [
            semantic_value(call.params), semantic_value(call.indices),
            [[name, scope.value] for name, scope in call._arg2scope.items()],
        ]
        rows.append([item.nodeid, providers, marks, parameters])
    return digest(encoded(rows))


# Pluggy removes out-of-scope nested conftest modules using a set of plugins.
@dataclass(eq=False)
class Cohort:
    modules: tuple[str, ...]
    baseline: dict | None = None
    selected: dict | None = None
    events: list = field(default_factory=list)
    started: float = 0.0
    collection_seconds: float = 0.0

    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_finish(self, session):
        if self.baseline is not None:
            return
        selected, rest = [], []
        for item in session.items:
            if module_path(item.nodeid) in self.modules:
                selected.append(item)
            else:
                rest.append(item)
        session.config.hook.pytest_deselected(items=rest)
        session.items[:] = selected

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection(self):
        self.started = perf_counter()
        return (yield)

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session):
        self.collection_seconds = perf_counter() - self.started
        nodes = [item.nodeid for item in session.items]
        if (session.testsfailed or not nodes or len(set(nodes)) != len(nodes)
                or set(map(module_path, nodes)) != set(self.modules)):
            raise ValueError("Scoped semantic proof needs one nonempty complete cohort")
        self.selected = {
            "nodes": nodes,
            "collection": collection_digest(session.items),
            "semantics": semantic_digest(session.items),
        }
        if self.baseline is not None and self.selected != self.baseline:
            raise ValueError("Scoped semantic collection changed before fixture setup")

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_fixture_setup(self, fixturedef, request):
        self.events.append([
            "fixture", request.node.nodeid, fixturedef.argname, fixturedef.baseid, fixturedef.scope,
            semantic_value(getattr(request, "param", None)), hasattr(request, "param"),
        ])
        return (yield)

    def pytest_fixture_post_finalizer(self, fixturedef, request):
        # Pytest can finalize an already empty cached fixture while releasing
        # several dependents. Retain the actual cache lifetime closure only.
        if fixturedef.cached_result is not None:
            self.events.append(["fixture-finalize", request.node.nodeid,
                                fixturedef.argname, fixturedef.baseid, fixturedef.scope])

    def pytest_runtest_logreport(self, report):
        # Current ordinary Fast CI has a separate strict verifier governing
        # known skips and unittest subtests. This is equivalent observation,
        # not authorization to accept new skip reasons or any xfail.
        subtest = isinstance(report, getattr(pytest, "SubtestReport", ()))
        self.events.append([
            "subtest" if subtest else "phase", report.nodeid, report.when,
            report.outcome, hasattr(report, "wasxfail"), skip_reason(report),
        ])


def run_arm(mode, modules, output, baseline_path=None):
    if mode == "scoped":
        baseline = json.loads(baseline_path.read_bytes())["selection"]
        modules = tuple(dict.fromkeys(map(module_path, baseline["nodes"])))
        checked_module_paths(modules, tracked_modules())
    else:
        baseline = None
    plugin = Cohort(modules, baseline=baseline)
    plugins = [plugin]
    basetemp = output.parent / (mode + "-tmp")
    if output.exists() or output.is_symlink() or basetemp.exists() or basetemp.is_symlink():
        raise ValueError("Scoped proof requires new artifact and pytest temporary paths")
    args = ["-o", "addopts=", "-m", "pr_critical", "--maxfail=1", "-q",
            "-p", "no:cacheprovider", "--basetemp", str(basetemp)]
    if baseline is not None:
        # Same narrowed pytest path and structural gate as the scoped runner.
        plugins.append(ScopedPartition({"shards": [baseline]}, 0))
        args.extend(("--", *modules))
    result = pytest.main(args, plugins=plugins)
    if result == pytest.ExitCode.OK:
        if plugin.selected is None or any(e[-2] for e in plugin.events if e[0] in ("phase", "subtest")):
            raise ValueError("Scoped semantic proof lost selection or saw an xfail/xpass")
        with output.open("xb") as stream:
            stream.write(encoded({"selection": plugin.selected, "events": plugin.events,
                                  "collection_seconds": plugin.collection_seconds}))
    return int(result)


def compare(full, scoped):
    if full["selection"] != scoped["selection"]:
        raise ValueError("Scoped semantic A/B selection differs")
    if full["events"] != scoped["events"]:
        raise ValueError("Scoped semantic A/B execution trace differs")
    nodes = set(full["selection"]["nodes"])
    phases = [event for event in full["events"] if event[0] == "phase"]
    if {phase[1] for phase in phases} != nodes:
        raise ValueError("Incomplete scoped execution evidence")
    for event in full["events"]:
        if event[0] in ("phase", "subtest"):
            validate_report({
                "kind": event[0], "node_id": event[1], "phase": event[2],
                "outcome": event[3], "xfail": event[4], "skip_reason": event[5],
            }, strict=True)
    for node in nodes:
        observed = [e for e in phases if e[1] == node]
        if len(observed) == 2:
            if [(e[2], e[3]) for e in observed] != [("setup", "skipped"), ("teardown", "passed")]:
                raise ValueError("Incomplete scoped execution evidence after skipped setup")
        elif len(observed) != 3 or (
            [(observed[0][2], observed[0][3]), (observed[2][2], observed[2][3])]
                != [("setup", "passed"), ("teardown", "passed")]
            or observed[1][2] != "call"
            or observed[1][3] not in ("passed", "skipped")
        ):
            raise ValueError("Incomplete scoped execution evidence")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new directory outside checkout")
    parser.add_argument("--timeout", type=int, default=300, help="per local arm in seconds (default 300)")
    parser.add_argument("--arm", choices=("full", "scoped"), help=argparse.SUPPRESS)
    parser.add_argument("--baseline", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("modules", nargs="+", help="one or two tracked tests/*.py modules")
    args = parser.parse_args()
    modules = tuple(module_path(path + "::probe") for path in args.modules)
    if len(set(modules)) != len(modules) or not 1 <= len(modules) <= 2:
        parser.error("Choose one or two distinct test modules")
    if args.timeout <= 0 or bool(args.baseline) != (args.arm == "scoped"):
        parser.error("Invalid proof limits or internal arm identity")
    checked_module_paths(modules, tracked_modules())
    out = outside_checkout(args.out)
    if os.environ.get("GITHUB_ACTIONS"):
        parser.error("This local review proof does not run in GitHub Actions")
    if args.arm:
        if args.baseline is not None and outside_checkout(args.baseline).parent != out.parent:
            parser.error("Expected the sibling review baseline")
        return run_arm(args.arm, modules, out, args.baseline)
    identity = context()
    if identity["action"] is not None:
        parser.error("This local review proof does not run in GitHub Actions")
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Set PYTHONHASHSEED=0 for both fresh Python processes")
    out.mkdir(exist_ok=False)
    arms = {}
    elapsed = {}
    for mode in ("full", "scoped"):
        path = out / (mode + ".json")
        command = [sys.executable, "-B", "-m", MODULE, "--arm", mode, "--out", str(path)]
        if mode == "scoped":
            command.extend(("--baseline", str(out / "full.json")))
        started = perf_counter()
        with (out / (mode + ".log")).open("xb") as stream:
            subprocess.run([*command, *modules], check=True, stdout=stream, stderr=subprocess.STDOUT,
                           timeout=args.timeout)
        elapsed[mode] = perf_counter() - started
        arms[mode] = json.loads(path.read_bytes())
        if context() != identity:
            raise ValueError("Scoped A/B lost its checkout or environment evidence")
    compare(arms["full"], arms["scoped"])
    report = {
        "schema": SCHEMA, "identity": identity, "modules": modules,
        "cases": len(arms["full"]["selection"]["nodes"]), "events": len(arms["full"]["events"]),
        "semantics_sha256": arms["full"]["selection"]["semantics"],
        "collection_seconds": {mode: arm["collection_seconds"] for mode, arm in arms.items()},
        "wall_seconds": elapsed,
    }
    with (out / "comparison.json").open("xb") as stream:
        stream.write(encoded(report))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
