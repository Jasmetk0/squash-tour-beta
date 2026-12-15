"""Build or inspect an offline inventory of the current, clean Squash Engine checkout."""

from __future__ import annotations

import argparse
import gzip
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import tomllib
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

from . import review as code_review
from .catalog import (
    CLASSES,
    RETAIN,
    CaseIndex,
    collection_sites,
    critical_nodes,
    index_pytest,
    index_vitest,
    overlap,
    saved_v2_source,
)
from .evidence import attach_durations, git
from .paths import LOCAL, Workspace, confined, parse_json, read_json, read_regular
from .sources import Modules, closure, dependencies, python_facts, web_facts
from .workflows import describe_workflow

HERE = Path(__file__).resolve().parent
VERSION = "squash.test-inventory.v1"


def verify_clean_index(root: Path) -> None:
    # A locally clean-looking status can conceal a changed assertion. Recheck
    # both the index visibility and status before and after the collectors.
    flags = subprocess.check_output(["git", "ls-files", "-v", "-z"], cwd=root)
    if any(entry and not entry.startswith(b"H ") for entry in flags.split(b"\0")):
        raise ValueError("Use a full checkout without hidden Git index entries")
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Use a clean checkout for reproducible collection")


def checkout(root: Path) -> dict:
    if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("Point --root at the repository root")
    verify_clean_index(root)
    return {"sha": git(root, "rev-parse", "HEAD"), "tree": git(root, "rev-parse", "HEAD^{tree}")}


def shell_references(source: str) -> set[str]:
    """Take the last script suffix in each token, scanning long tokens just once."""
    names = set()
    for token in re.findall(r"[\w.-]+", source):
        end = max(
            (m.end() for m in re.finditer(r"\.(?:py|mjs)\b", token) if m.start()),
            default=0,
        )
        if end:
            names.add(token[:end])
    return names


def check_frontend_tools(root: Path) -> None:
    """Reject missing or redirected entry points before starting Node."""
    for package in ("typescript/package.json", "vitest/package.json", "vitest/vitest.mjs"):
        path = confined(root, Path("web/node_modules") / package)
        if not path.is_file():
            raise ValueError(f"Install the locked frontend dependencies inside this checkout: {package}")


def inspect_web(root: Path, tracked: set[str], index: Modules) -> tuple[dict, dict]:
    check_frontend_tools(root)
    inputs = sorted(path for path in tracked if path.endswith((".ts", ".tsx", ".mjs")))
    web = json.loads(
        subprocess.check_output(
            ["node", str(HERE / "web_deps.mjs")],
            input=json.dumps(inputs),
            cwd=root,
            text=True,
        )
    )
    graph = {path: web_facts(path, row, index) for path, row in web.pop("modules").items()}
    return graph, web


def shell_facts(source: str, index: Modules) -> dict:
    return {
        "imports": [],
        "possible_files": sorted(index.candidates(shell_references(source))),
        "opaque_shell": True,
    }


def native_facts(source: str, index: Modules) -> dict:
    local = re.findall(r'^#include "(.*?)"', source, re.MULTILINE)
    return {
        "imports": sorted(index.candidates(set(local))),
        "native_includes_only": True,
    }


def inspect_sources(root: Path, tracked: set[str]) -> tuple[dict, dict]:
    index = Modules(tracked)
    graph, web = inspect_web(root, tracked, index)
    for path in sorted(tracked):
        if path.endswith((".py", ".spec")):
            graph[path] = python_facts(root, path, index)
        if path.endswith((".bat", ".sh")):
            graph[path] = shell_facts(read_regular(root, Path(path)).decode("utf-8"), index)
        if path.endswith((".cpp", ".hpp")):
            graph[path] = native_facts(read_regular(root, Path(path)).decode("utf-8"), index)
    return graph, web


def collection_roots(root: Path) -> tuple[list[str], list[str]]:
    config = tomllib.loads(read_regular(root, Path("pyproject.toml")).decode("utf-8"))
    testpaths = config["tool"]["pytest"]["ini_options"]["testpaths"]
    roots = list(dict.fromkeys([*testpaths, "tests", "tools/tests"]))
    for value in roots:
        source = confined(root, Path(value))
        if value.startswith("-") or not source.is_dir():
            raise ValueError(f"Unknown test directory {value}")
    return testpaths, roots


def collect_backend(root: Path, graph: dict) -> tuple[dict, dict, dict]:
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(("src", ".")),
        "PYTHONHASHSEED": "0",
    }
    if any(env.get(k) for k in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONOPTIMIZE")):
        raise ValueError("Use the locked environment without pytest or optimization overrides")
    testpaths, roots = collection_roots(root)
    raw = subprocess.check_output([sys.executable, "-P", str(HERE / "collect.py"), *roots], cwd=root, env=env)
    collection = parse_json(raw)
    collection["testpaths"] = testpaths
    cases = index_pytest(collection, graph, testpaths)
    critical = critical_nodes(cases, graph)
    check_critical(root, env, critical)
    return collection, cases, critical


def collect_frontend(root: Path, tracked: set[str], scratch: Path) -> dict:
    web = root / "web"
    with tempfile.TemporaryDirectory(dir=scratch) as temporary:
        frontend = Path(temporary) / "vitest.json"
        subprocess.run(
            [
                "node",
                "node_modules/vitest/vitest.mjs",
                "list",
                f"--json={frontend}",
                "--maxWorkers=1",
                "--includeTaskLocation",
            ],
            cwd=web,
            check=True,
        )
        return index_vitest(read_json(scratch, frontend), web, tracked)


def collect_cases(root: Path, tracked: set[str], graph: dict, scratch: Path) -> tuple[dict, CaseIndex, dict]:
    collection, cases, critical = collect_backend(root, graph)
    vitest = collect_frontend(root, tracked, scratch)
    collection["vitest"] = read_json(root, Path("web/node_modules/vitest/package.json"))["version"]
    expected = {p for p in tracked if re.search(r"(^|/)test_[^/]+\.py$|_test\.py$|\.(test|spec)\.tsx?$", p)}
    missing = expected - cases.keys() - vitest.keys()
    if missing:
        raise ValueError(f"Uncollected test modules {sorted(missing)}")
    return collection, CaseIndex(cases, vitest), critical


def check_critical(root: Path, env: dict, critical: dict) -> None:
    raw = subprocess.check_output(
        [sys.executable, "-m", "pytest", "--collect-only", "-o", "addopts=", "-q", "-m", "pr_critical"],
        cwd=root,
        env=env,
        text=True,
    )
    lines = [line for line in raw.splitlines() if ".py::" in line]
    if not critical or lines != [node for nodes in critical.values() for node in nodes]:
        raise ValueError("Default pr_critical collection differs from the inventory")


def valid_review(row: dict) -> bool:
    keep, roles = row["keep"], row["roles"]
    if not isinstance(keep, str) or not keep.strip():
        return False
    if not isinstance(roles, str) or not roles:
        return False
    return roles == "".join(sorted(set(roles))) and set(roles) <= (CLASSES.keys() - {"G"})


def check_storage_role(name: str, roles: str, imports: list[str]) -> None:
    if "C" not in roles and any(map(saved_v2_source, imports)):
        raise ValueError(f"Saved v2 classification must retain legacy compatibility for {name}")


def check_annotation(name: str, row: dict, graph: dict, workflows: dict) -> None:
    if name not in graph and name not in workflows:
        raise ValueError(f"Unknown reviewed path {name}")
    if not valid_review(row):
        raise ValueError(f"Missing retention reason or invalid classification for {name}")
    check_storage_role(name, row["roles"], graph.get(name, {}).get("imports", []))


def read_review(review: dict | None, revision: dict, graph: dict, workflows: dict) -> dict:
    if review is None:
        return {}
    if review["revision"] != revision:
        raise ValueError("Review notes refer to a different source revision")
    for name, row in review["records"].items():
        check_annotation(name, row, graph, workflows)
    return review["records"]


def versions(root: Path, runtime: dict, collection: dict) -> dict:
    locks = (".github/requirements/fast-ci-linux.lock.txt", "web/package-lock.json")
    return {
        **runtime,
        "python": platform.python_version(),
        "system": platform.system(),
        "architecture": platform.machine(),
        "pyyaml": version("PyYAML"),
        "pytest": collection["pytest"],
        "vitest": collection["vitest"],
        "lock_sha256": {p: sha256(read_regular(root, Path(p))).hexdigest() for p in locks},
    }


def tracked_files(root: Path) -> set[str]:
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    tracked = set(paths.decode().rstrip("\0").split("\0"))
    if any((root / p).is_symlink() or not (root / p).is_file() for p in tracked):
        raise ValueError("A complete checkout of regular files is required")
    return tracked


def inspect_workflows(root: Path, tracked: set[str]) -> dict:
    return {
        p: describe_workflow(read_regular(root, Path(p)).decode("utf-8"), tracked)
        for p in sorted(tracked)
        if p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml"))
    }


def build(root: Path, timings: dict | None, review: dict | None, scratch: Path) -> dict:
    revision = checkout(root)
    tracked = tracked_files(root)
    workflows = inspect_workflows(root, tracked)
    graph, runtime = inspect_sources(root, tracked)
    notes = read_review(review, revision, graph, workflows)
    collection, cases, critical = collect_cases(root, tracked, graph, scratch)
    modules = cases.build_modules(graph, workflows, collection, notes)
    result = {
        "schema": VERSION,
        "revision": revision,
        "classes": CLASSES,
        "retention_basis": RETAIN,
        "runtime": versions(root, runtime, collection),
        "testpaths": collection["testpaths"],
        "modules": modules,
        "workflows": workflows,
        "collection_sites": collection_sites(workflows),
        "web_scripts": read_json(root, Path("web/package.json"))["scripts"],
        "fixtures": collection["providers"],
        "calendar_plan": collection["calendar_plan"],
        "overlap": overlap(graph, collection),
        "graph": graph,
        "timings": attach_durations(root, modules, critical, timings),
    }
    if checkout(root) != revision:
        raise ValueError("Source revision changed during collection")
    return result


def collection_counts(rows) -> dict:
    counts, cases, markers = Counter(), Counter(), Counter()
    for row in rows:
        counts[row["kind"]] += 1
        cases[row["kind"]] += len(row["cases"])
        markers.update(row["markers"])
    return {
        "modules": dict(counts),
        "cases": dict(cases),
        "all_pytest_markers": dict(markers),
    }


def duration_counts(rows) -> dict:
    critical = [row for row in rows if "critical_seconds" in row]
    return {
        "default_critical": sum(row["markers"]["pr_critical"] for row in critical),
        "default_critical_modules": len(critical),
        "modules_with_observed_phases": sum(
            row["critical_seconds"]["observed_phases"] is not None for row in critical
        ),
        "modules_with_matching_estimate_count": sum(
            row["critical_seconds"]["estimated_phases"] is not None for row in critical
        ),
    }


def repeated_vitest_labels(data: dict) -> int:
    labels = Counter(
        (path, case["name"], case["location"]["line"], case["location"]["column"])
        for path, row in data["modules"].items()
        if row["kind"] == "vitest"
        for case in row["cases"]
    )
    return sum(n > 1 for n in labels.values())


def role_counts(rows) -> dict:
    return dict(Counter(role for row in rows for role in row["roles"]))


def workflow_counts(workflows: dict) -> dict:
    return {
        "workflows": len(workflows),
        "reviewed_workflows": sum(bool(row["review"]) for row in workflows.values()),
        "jobs_before_matrix": sum(len(row["jobs"]) for row in workflows.values()),
    }


def outside_default(data: dict) -> int:
    return sum(
        len(row["cases"])
        for path, row in data["modules"].items()
        if data["graph"][path].get("default_testpath") is False
    )


def pytest_counts(data: dict) -> dict:
    pytest_rows = [row for row in data["modules"].values() if row["kind"] == "pytest"]
    return {
        "nodes_with_possible_fixtures": sum(
            "possible_fixtures" in case for row in pytest_rows for case in row["cases"]
        ),
        "pytest_roles": role_counts(pytest_rows),
        "outside_default": outside_default(data),
    }


def summary(data: dict) -> dict:
    rows = data["modules"].values()
    return {
        **collection_counts(rows),
        **duration_counts(rows),
        **workflow_counts(data["workflows"]),
        **pytest_counts(data),
        "graph_paths": len(data["graph"]),
        "reviewed_modules": sum(bool(row["review"]) for row in rows),
        "fixture_providers": len(data["fixtures"]),
        "vitest_repeated_label_locations": repeated_vitest_labels(data),
        "module_roles": role_counts(rows),
        "uncollected_definitions": len(data["overlap"]["uncollected_definitions"]),
        "repeated_body_groups": len(data["overlap"]["repeated_bodies"]),
    }


def manifest(data: dict, raw: bytes) -> dict:
    report = {key: data[key] for key in ("schema", "revision", "runtime", "timings")}
    report.update(counts=summary(data), json_sha256=sha256(raw).hexdigest())
    return report


def write(data: dict, output: Path, *, workspace: Workspace = LOCAL) -> None:
    raw = json.dumps(
        data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()
    report = manifest(data, raw)
    summary_bytes = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    workspace.save(output, gzip.compress(raw, mtime=0), summary_bytes)


def pytest_details(data: dict, case: dict) -> dict:
    origin, symbol = case["definition"].split("::")
    keys = set(case["fixtures"].values()) | set(case.get("possible_fixtures", {}).values())
    return {
        "revision": data["revision"],
        "case": case,
        "contract": data["graph"][origin]["contracts"][symbol],
        "providers": {k: data["fixtures"][k] for k in sorted(keys) if k in data["fixtures"]},
        "calendar_components": sorted(
            name for name, spec in data["calendar_plan"].items() if case["id"] in spec["selectors"]
        ),
    }


def vitest_details(data: dict, path: str, case: dict) -> dict:
    return {
        "revision": data["revision"],
        "path": path,
        "case": case,
        "mock_lines": data["graph"][path]["mock_lines"],
    }


def case_details(data: dict, identity: str) -> dict:
    path, _, suffix = identity.partition("::")
    row = data["modules"].get(path, {})
    kind = row.get("kind")
    for case in row.get("cases", ()):
        if kind == "vitest" and str(case["ordinal"]) == suffix:
            return vitest_details(data, path, case)
        if kind == "pytest" and case["id"] == identity:
            return pytest_details(data, case)
    raise ValueError(f"No collected case for {identity}")


def retention_reasons(data: dict, module: dict | None) -> list:
    if not module:
        return []
    if review := module.get("review"):
        return [review["keep"]]
    return [data["retention_basis"][role] for role in module["roles"]]


def verified_archive(directory: Path, workspace: Workspace, *, expected: str | None = None) -> dict:
    report, archive = workspace.load(directory)
    raw = gzip.decompress(archive)
    if expected is not None and sha256(raw).hexdigest() != expected:
        raise ValueError("Inventory differs from the reviewed snapshot")
    data = parse_json(raw)
    if report["schema"] != VERSION or report != manifest(data, raw):
        raise ValueError("Inventory digest or version mismatch")
    return data


def show(directory: Path, path: str, *, workspace: Workspace = LOCAL) -> dict:
    return details(verified_archive(directory, workspace), path)


def details(data: dict, path: str) -> dict:
    if "::" in path:
        return case_details(data, path)
    if path in data["workflows"]:
        return {"revision": data["revision"], "workflow": data["workflows"][path]}
    graph = data["graph"]
    if path not in graph:
        raise ValueError(f"No source or workflow record for {path}")
    module = data["modules"].get(path)
    return {
        "revision": data["revision"],
        "module": module,
        "retention_reasons": retention_reasons(data, module),
        "direct": graph[path],
        "indirect": sorted(closure(graph, path) - dependencies(graph[path])),
        "referenced_by": sorted(p for p, facts in graph.items() if path in dependencies(facts)),
    }


def create(args, workspace: Workspace) -> None:
    root = workspace.source(args.root)
    output = workspace.destination(args.output)
    if root != workspace.repository and output.is_relative_to(root):
        raise ValueError("Keep inventory output outside the audited clone")
    review = workspace.review(args.review)
    timings = workspace.timings(args.timings)
    workspace.scratch.mkdir(exist_ok=True)
    data = build(root, timings, review, workspace.scratch)
    write(data, output, workspace=workspace)


def reviewed(args, *, workspace: Workspace = LOCAL) -> dict:
    data = verified_archive(workspace.committed, workspace, expected=code_review.INVENTORY)
    notes = code_review.read(workspace, data)
    read_review(notes, data["revision"], data["graph"], data["workflows"])
    result = code_review.report(args, notes, data, workspace)
    if args.identity is not None:
        result["inventory"] = details(data, args.identity)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    builder = commands.add_parser("build", help="Collect trusted code into a new output directory")
    builder.add_argument(
        "--root", type=Path, default=LOCAL.repository, help="This repository or a checkout under work/"
    )
    builder.add_argument("--output", type=Path, required=True, help="Fresh report directory under work/")
    builder.add_argument("--review", type=Path, help="Committed inventory review.json or a file under work/")
    builder.add_argument("--timings", type=Path, help="Verified timing JSON under work/")
    query = commands.add_parser("show", help="Read a path, pytest node ID or Vitest file::ordinal")
    query.add_argument("directory", type=Path, help="Committed inventory or generated report under work/")
    query.add_argument("path")
    code_review.add_command(commands)
    args = parser.parse_args()
    try:
        if args.action == "build":
            create(args, LOCAL)
        else:
            result = reviewed(args) if args.action == "review" else show(args.directory, args.path)
            print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
