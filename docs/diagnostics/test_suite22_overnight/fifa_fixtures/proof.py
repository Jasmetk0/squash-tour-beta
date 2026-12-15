"""Check the exact baseline-to-candidate fixture transformation and paired runs."""

from __future__ import annotations

import argparse
import ast
import json
from statistics import mean

from fixtures import BUILDERS, fixture_name
from series import LABELS, capture, read_artifact, workspace

from scripts.profile_native_week_ab import digest, exact_commit, git, require, write


def manifest(pin):
    files = {}
    for entry in git("ls-tree", "-r", "-z", pin).split("\0"):
        if entry:
            header, name = entry.split("\t", 1)
            files[name] = header
    return files


def unchanged_inputs(baseline, candidate):
    old, new = manifest(baseline), manifest(candidate)
    added = {
        "tests/application/test_fifa_report_fixtures.py",
        "tests/support/fifa_reports.py",
    }
    changed = {path for path in old if old[path] != new.get(path)}
    require(
        new.keys() - old.keys() == added and changed == set(BUILDERS),
        "Different files or unexpected inputs",
    )
    same = {path: value for path, value in old.items() if path not in changed}
    return {
        "changed": sorted(changed),
        "added": sorted(added),
        "unchanged_paths": len(same),
        "unchanged_path_mode_type_oid_sha256": digest(same),
        "unchanged_file_counts": {
            root: sum(path.startswith(root + "/") for path in same)
            for root in ("src", "scripts", "config")
        },
    }


def contracts(path, builder, ref, candidate):
    return check_source(
        path, builder, git("show", f"{ref}:{path}"), git("show", f"{candidate}:{path}")
    )


def direct_calls(tests, builder):
    return {
        fn.name: sum(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == builder
            for n in ast.walk(fn)
        )
        for fn in tests
    }


def check_source(path, builder, before, after):
    old, new = ast.parse(before), ast.parse(after)
    fixture = fixture_name(builder)
    old_tests = [n for n in old.body if isinstance(n, ast.FunctionDef)]
    new_tests = [
        n
        for n in new.body
        if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
    ]
    require(
        [n.name for n in old_tests] == [n.name for n in new_tests],
        f"{path}: tests differ",
    )
    direct = {
        "before": direct_calls(old_tests, builder),
        "after": direct_calls(new_tests, builder),
    }
    moved = []
    binding = ast.parse(f"{fixture} = {builder}()").body[0]
    for a, b in zip(old_tests, new_tests, strict=True):
        if ast.dump(a) == ast.dump(b):
            continue
        moved.append(a.name)
        require(
            ast.dump(b.args)
            == ast.dump(ast.parse(f"def f({fixture}): pass").body[0].args),
            f"{path}: unexpected fixture binding",
        )
        b.args = ast.parse("def f(): pass").body[0].args
        if ast.dump(a.body[0]) == ast.dump(binding):
            b.body.insert(0, binding)
        else:
            require(fixture == "sets", f"{path}: unexpected change")
            subscript = b.body[0].value
            require(
                isinstance(subscript, ast.Subscript)
                and ast.dump(subscript.value)
                == ast.dump(ast.Name(id="sets", ctx=ast.Load())),
                f"{path}: changed subset",
            )
            subscript.value = binding.value
        require(ast.dump(a) == ast.dump(b), f"{path}::{a.name}: changed test body")
    # Include every import, constant and marker. Permit only the support import,
    # fixture definitions and relocation of the module-level marker below imports.
    extra = ast.parse(f"""
from tests.support.fifa_reports import report_copies
@pytest.fixture(scope="module")
def _report_copies():
    yield from report_copies({builder}())

@pytest.fixture
def {fixture}(_report_copies):
    return _report_copies()
""")
    require(
        sorted(map(ast.dump, old.body + extra.body)) == sorted(map(ast.dump, new.body)),
        f"{path}: unexpected module change",
    )
    return {
        "fixture": fixture,
        "builder": builder,
        "using_copy": moved,
        "direct_calls_in_test_bodies": direct,
        "tests": len(old_tests),
        "assert_statements": sum(isinstance(n, ast.Assert) for n in ast.walk(old)),
        "original_functions_ast_sha256": digest(list(map(ast.dump, old_tests))),
    }


def fixture_counts(run, modules, shared):
    counts = run["fixture_invocations"]
    seconds = run["fixture_seconds"]
    checks = {}
    for path, spec in modules.items():
        for name, expected in (
            ("_report_copies", 1),
            (spec["fixture"], len(spec["using_copy"])),
        ):
            keys = [
                k
                for k in counts
                if k.startswith(f"{path}:") and k.endswith(f"::{name}")
            ]
            observed = sum(counts[k] for k in keys)
            require(
                observed == (expected if shared else 0),
                f"{path}: unexpected {name} setups",
            )
            if observed:
                checks[f"{path}::{name}"] = {
                    "setups": observed,
                    "seconds": round(sum(seconds[k] for k in keys), 6),
                }
    return checks


def charged_calls(directory, label, modules):
    """Charge the module build to its first function fixture, verified in pytest events."""
    records = read_artifact(capture(directory, label), "events.jsonl")
    fixtures = [
        r for r in map(json.loads, records.splitlines()) if r["kind"] == "fixture_setup"
    ]
    calls = {}
    for path, spec in modules.items():
        direct = spec["direct_calls_in_test_bodies"]
        charged = dict(direct["before" if label.startswith("a") else "after"])
        if label.startswith("b"):
            rows = [r for r in fixtures if r["fixture"].startswith(path + ":")]
            expected = spec["using_copy"][::-1] if label == "be" else spec["using_copy"]
            actual = [
                r["owner_node_id"]
                for r in rows
                if r["fixture"].endswith("::" + spec["fixture"])
            ]
            require(
                rows[0]["fixture"].endswith("::_report_copies")
                and actual == [path + "::" + n for n in expected],
                f"{label} {path}: unexpected order of private copies",
            )
            charged[expected[0]] += 1
        calls.update({path + "::" + test: n for test, n in charged.items()})
    return calls


def run_environment(control):
    return {
        k: control[k]
        for k in (
            "source_tree",
            "scripts",
            "config",
            "lock",
            "affinity",
            "python",
            "hardware",
            "platform",
            "dependencies",
            "driver_sha256",
            "runner_sha256",
            "metrics_sha256",
            "process_measurement_sha256",
            "pythonhashseed",
            "new_run_storage",
        )
    }


def verify_identity(run, label, expected, reference):
    require(
        run["passed"] and run["pytest_exit"] == 0 and run["commit"] == expected,
        label,
    )
    require(
        run["evidence"] == label.endswith("e")
        and run["reverse"] == (label == "be"),
        label,
    )
    require(
        run["nodes"] == (reference["nodes"][::-1] if label == "be" else reference["nodes"]),
        f"{label}: different nodes",
    )
    require(
        all(run[k] == v for k, v in reference["environment"].items()),
        f"{label}: different environment",
    )
    require(list(run["node_seconds"]) == run["nodes"], f"{label}: execution order changed")


def summarize_run(run, modules, charges, shared):
    nodes = run["nodes"][::-1] if run["reverse"] else run["nodes"]
    seconds = run["node_seconds"]
    return {
        **{
            k: run[k]
            for k in (
                "commit",
                "evidence",
                "reverse",
                "wall_s",
                "cpu_s",
                "VmHWM",
                "io",
                "phases",
            )
        },
        "pytest_passed": len(nodes),
        "report_fixtures": fixture_counts(run, modules, shared),
        "builder_calls_by_node_in_list_order": [charges[n] for n in nodes],
        "seconds_by_node_in_list_order": [round(seconds[n], 6) for n in nodes],
        "seconds_by_module": {
            m: round(
                sum(t for n, t in seconds.items() if n.startswith(m + "::")), 6
            )
            for m in modules
        },
    }


def compare_fingerprints(runs, modules):
    for path, spec in modules.items():
        left, right = (runs[n]["fingerprints"][path] for n in ("ae", "be"))
        extra = int(spec["builder"] == "build_dimension_evidence_scores")
        require(
            len(left) == len(spec["using_copy"]) + extra and len(right) == 1 + extra,
            path,
        )
        require(len(set(left + right)) == 1, f"{path}: report changed")
        spec["report_sha256"] = left[0]
        spec["before_calls"] = len(left)
        spec["after_calls"] = len(right)


def abba(runs):
    delta = {}
    for metric in ("wall_s", "cpu_s", "VmHWM"):
        a, b = (mean(runs[f"{arm}{i}"][metric] for i in [1, 2]) for arm in "ab")
        delta[metric] = {
            "before": a,
            "after": b,
            "saved": a - b,
            "percent_saved": (a - b) * 100 / a,
        }
    return delta


def compare(directory, modules, ref, candidate):
    runs = {
        label: json.loads(read_artifact(capture(directory, label), "run.json"))
        for label in LABELS
    }
    control = runs["a1"]
    environment = run_environment(control)
    nodes = control["nodes"]
    require(
        len(nodes) == len(set(nodes)) == sum(v["tests"] for v in modules.values()),
        "Collection mismatch",
    )
    result = {"environment": environment, "nodes": nodes, "runs": {}}
    for label, run in runs.items():
        expected = ref if label.startswith("a") else candidate
        verify_identity(run, label, expected, result)
        charges = charged_calls(directory, label, modules)
        result["runs"][label] = summarize_run(run, modules, charges, expected == candidate)
    compare_fingerprints(runs, modules)
    result["unwrapped_abba_means"] = abba(runs)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=exact_commit)
    parser.add_argument("candidate", type=exact_commit)
    parser.add_argument("--measurements", action="store_true")
    args = parser.parse_args()
    evidence = {"baseline": args.baseline, "candidate": args.candidate}
    evidence["tracked_inputs"] = unchanged_inputs(args.baseline, args.candidate)
    evidence["modules"] = {
        p: contracts(p, b, args.baseline, args.candidate) for p, b in BUILDERS.items()
    }
    directory = workspace()
    if args.measurements:
        evidence.update(
            compare(
                directory, evidence["modules"], args.baseline, args.candidate
            )
        )
    name = "measurements.json" if args.measurements else "contracts.json"
    write(directory / name, evidence)
