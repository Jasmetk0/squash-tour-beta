"""Check the exact baseline-to-candidate fixture transformation and paired runs."""

from __future__ import annotations

import argparse
import ast
import json
from statistics import mean

from fixtures import BUILDERS, fixture_name
from series import LABELS, capture, fixture_events, read_artifact, workspace

from scripts.profile_native_week_ab import digest, exact_commit, git, require, write


def manifest(pin):
    files = {}
    for entry in git("ls-tree", "-r", "-z", pin).split("\0"):
        if entry:
            header, name = entry.split("\t", 1)
            files[name] = header
    return files


def input_counts(files):
    return {
        root: sum(path.startswith(root + "/") for path in files)
        for root in ("src", "scripts", "config")
    }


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
        "unchanged_file_counts": input_counts(same),
    }


def contracts(path, builder, ref, candidate):
    return check_source(
        path, builder, git("show", f"{ref}:{path}"), git("show", f"{candidate}:{path}")
    )


def direct_calls(tests, builder):
    def matches(node):
        if not isinstance(node, ast.Call):
            return False
        return isinstance(node.func, ast.Name) and node.func.id == builder

    return {fn.name: sum(map(matches, ast.walk(fn))) for fn in tests}


def restore_subset(stmt, binding, path):
    """Two original tests index the builder result directly."""
    require(isinstance(stmt, ast.Assign), f"{path}: changed subset")
    subscript = stmt.value
    require(isinstance(subscript, ast.Subscript), f"{path}: changed subset")
    expected = ast.Name(id="sets", ctx=ast.Load())
    require(ast.dump(subscript.value) == ast.dump(expected), f"{path}: changed subset")
    subscript.value = binding.value


def restore_call(path, original, current, binding):
    fixture = binding.targets[0].id
    expected = ast.parse(f"def f({fixture}): pass").body[0].args
    require(
        ast.dump(current.args) == ast.dump(expected),
        f"{path}: unexpected fixture binding",
    )
    current.args = ast.parse("def f(): pass").body[0].args
    if ast.dump(original.body[0]) == ast.dump(binding):
        current.body.insert(0, binding)
    else:
        require(fixture == "sets", f"{path}: unexpected change")
        restore_subset(current.body[0], binding, path)
    require(
        ast.dump(original) == ast.dump(current),
        f"{path}::{original.name}: changed test body",
    )


def restore_tests(path, originals, tests, binding):
    require(
        [n.name for n in originals] == [n.name for n in tests],
        f"{path}: tests differ",
    )
    moved = []
    for original, current in zip(originals, tests, strict=True):
        if ast.dump(original) != ast.dump(current):
            restore_call(path, original, current, binding)
            moved.append(original.name)
    return moved


def fixture_declarations(builder, fixture):
    return ast.parse(f"""
from tests.support.fifa_reports import report_copies
@pytest.fixture(scope="module")
def _report_copies():
    yield from report_copies({builder}())

@pytest.fixture
def {fixture}(_report_copies):
    return _report_copies()
""").body


def expected_body(original, tests, additions):
    """Move the marker below all imports and leave every other statement in order."""
    imports = [n for n in original.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    constants = [n for n in original.body if isinstance(n, ast.Assign)]
    require(
        len(imports + constants + tests) == len(original.body), "Unexpected baseline"
    )
    return [*imports, additions[0], *constants, *additions[1:], *tests]


def test_functions(module):
    functions = (n for n in module.body if isinstance(n, ast.FunctionDef))
    return [fn for fn in functions if fn.name.startswith("test_")]


def check_source(path, builder, before, after):
    old, new = ast.parse(before), ast.parse(after)
    fixture = fixture_name(builder)
    originals, tests = test_functions(old), test_functions(new)
    direct = {
        "before": direct_calls(originals, builder),
        "after": direct_calls(tests, builder),
    }
    binding = ast.parse(f"{fixture} = {builder}()").body[0]
    moved = restore_tests(path, originals, tests, binding)
    body = expected_body(old, originals, fixture_declarations(builder, fixture))
    require(
        list(map(ast.dump, body)) == list(map(ast.dump, new.body)),
        f"{path}: unexpected module change",
    )
    return {
        "fixture": fixture,
        "builder": builder,
        "using_copy": moved,
        "direct_calls_in_test_bodies": direct,
        "tests": len(originals),
        "assert_statements": sum(isinstance(n, ast.Assert) for n in ast.walk(old)),
        "original_functions_ast_sha256": digest(list(map(ast.dump, originals))),
    }


def setup_summary(run, path, name, expected):
    counts = run["fixture_invocations"]
    keys = [k for k in counts if k.startswith(f"{path}:") and k.endswith(f"::{name}")]
    observed = sum(counts[k] for k in keys)
    require(observed == expected, f"{path}: unexpected {name} setups")
    seconds = sum(run["fixture_seconds"][k] for k in keys)
    return {"setups": observed, "seconds": round(seconds, 6)}


def fixture_counts(run, modules, shared):
    checks = {}
    for path, spec in modules.items():
        expected = {"_report_copies": 1, spec["fixture"]: len(spec["using_copy"])}
        for name, count in expected.items():
            summary = setup_summary(run, path, name, count if shared else 0)
            if summary["setups"]:
                checks[f"{path}::{name}"] = summary
    return checks


def first_consumer(path, spec, fixtures, label):
    rows = [r for r in fixtures if r["fixture"].startswith(path + ":")]
    consumers = spec["using_copy"]
    if label == "be":
        consumers = consumers[::-1]
    expected = [("_report_copies", "module", path)]
    expected.extend((spec["fixture"], "function", f"{path}::{n}") for n in consumers)
    actual = [
        (r["fixture"].split("::")[-1], r["scope"], r["owner_node_id"]) for r in rows
    ]
    require(actual == expected, f"{label} {path}: unexpected order of private copies")
    return consumers[0]


def charged_calls(fixtures, label, modules):
    """Charge the module build to its first function fixture, verified in pytest events."""
    shared = label.startswith("b")
    calls = {}
    for path, spec in modules.items():
        direct = spec["direct_calls_in_test_bodies"]
        charged = dict(direct["after" if shared else "before"])
        if shared:
            charged[first_consumer(path, spec, fixtures, label)] += 1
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
        run["evidence"] == label.endswith("e") and run["reverse"] == (label == "be"),
        label,
    )
    require(
        run["nodes"]
        == (reference["nodes"][::-1] if label == "be" else reference["nodes"]),
        f"{label}: different nodes",
    )
    require(
        all(run[k] == v for k, v in reference["environment"].items()),
        f"{label}: different environment",
    )
    require(
        list(run["node_seconds"]) == run["nodes"], f"{label}: execution order changed"
    )


def per_module(seconds, modules):
    totals = dict.fromkeys(modules, 0.0)
    for node, elapsed in seconds.items():
        totals[node.partition("::")[0]] += elapsed
    return {module: round(value, 6) for module, value in totals.items()}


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
        "seconds_by_module": per_module(seconds, modules),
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


def expected_nodes(modules):
    return [
        f"{path}::{name}"
        for path, spec in modules.items()
        for name in spec["direct_calls_in_test_bodies"]["before"]
    ]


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
    require(nodes == expected_nodes(modules), "Collection differs from test source")
    result = {"environment": environment, "nodes": nodes, "runs": {}}
    for label, run in runs.items():
        expected = ref if label.startswith("a") else candidate
        verify_identity(run, label, expected, result)
        fixtures = fixture_events(capture(directory, label), run)
        charges = charged_calls(fixtures, label, modules)
        result["runs"][label] = summarize_run(
            run, modules, charges, expected == candidate
        )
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
            compare(directory, evidence["modules"], args.baseline, args.candidate)
        )
    name = "measurements.json" if args.measurements else "contracts.json"
    write(directory / name, evidence)
