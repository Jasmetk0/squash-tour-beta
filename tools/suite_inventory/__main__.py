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

from .catalog import (
    CLASSES,
    RETAIN,
    build_modules,
    collection_sites,
    critical_nodes,
    index_pytest,
    index_vitest,
    overlap,
)
from .evidence import attach_durations, git, read_json
from .sources import Modules, closure, dependencies, python_facts, web_facts
from .workflows import describe_workflow

HERE = Path(__file__).resolve().parent
VERSION = "squash.test-inventory.v1"


def checkout(root: Path) -> dict:
    if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("Point --root at the repository root")
    # A locally clean-looking status can conceal a changed assertion. Recheck
    # both the index visibility and status before and after the collectors.
    flags = subprocess.check_output(["git", "ls-files", "-v", "-z"], cwd=root)
    if any(entry and not entry.startswith(b"H ") for entry in flags.split(b"\0")):
        raise ValueError("Use a full checkout without hidden Git index entries")
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Use a clean checkout for reproducible collection")
    return {"sha": git(root, "rev-parse", "HEAD"), "tree": git(root, "rev-parse", "HEAD^{tree}")}


def inspect_sources(root: Path, tracked: set[str]) -> tuple[dict, dict]:
    index = Modules(tracked)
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
    for path in sorted(tracked):
        if path.endswith((".py", ".spec")):
            graph[path] = python_facts(root, path, index)
        elif path.endswith((".bat", ".sh")):
            literals = re.findall(r"[\w.-]+\.(?:py|mjs)\b", (root / path).read_text(encoding="utf-8"))
            graph[path] = {
                "imports": [],
                "possible_files": sorted(index.candidates(set(literals))),
                "opaque_shell": True,
            }
        elif path.endswith((".cpp", ".hpp")):
            local = re.findall(r'^#include "(.*?)"', (root / path).read_text(encoding="utf-8"), re.MULTILINE)
            graph[path] = {"imports": sorted(index.candidates(set(local))), "native_includes_only": True}
    return graph, web


def collect_cases(root: Path, tracked: set[str], graph: dict) -> tuple[dict, dict, dict, dict]:
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    testpaths = config["tool"]["pytest"]["ini_options"]["testpaths"]
    roots = list(dict.fromkeys([*testpaths, "tests", "tools/tests"]))
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(("src", ".")), "PYTHONHASHSEED": "0"}
    if any(env.get(k) for k in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONOPTIMIZE")):
        raise ValueError("Use the locked environment without pytest or optimization overrides")
    with tempfile.TemporaryDirectory() as temporary:
        backend = Path(temporary) / "collection.json"
        subprocess.run(
            [sys.executable, "-P", str(HERE / "collect.py"), str(backend), *roots],
            cwd=root,
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        collection = read_json(backend)
        collection["testpaths"] = testpaths
        cases = index_pytest(collection, graph, testpaths)
        critical = critical_nodes(cases, graph)
        check_critical(root, env, critical)
        web = root / "web"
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
        vitest = index_vitest(read_json(frontend), web, tracked)
        collection["vitest"] = read_json(web / "node_modules/vitest/package.json")["version"]
    expected = {p for p in tracked if re.search(r"(^|/)test_[^/]+\.py$|_test\.py$|\.(test|spec)\.tsx?$", p)}
    missing = expected - cases.keys() - vitest.keys()
    if missing:
        raise ValueError(f"Uncollected test modules {sorted(missing)}")
    return collection, cases, critical, vitest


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


def read_review(path: Path | None, revision: dict, graph: dict, workflows: dict) -> dict:
    if path is None:
        return {}
    review = read_json(path)
    if review["revision"] != revision:
        raise ValueError("Review notes refer to a different source revision")
    for name, row in review["records"].items():
        if name not in graph and name not in workflows:
            raise ValueError(f"Unknown reviewed path {name}")
        roles = row["roles"]
        if (
            not isinstance(row["keep"], str)
            or not row["keep"].strip()
            or not isinstance(roles, str)
            or not roles
            or roles != "".join(sorted(set(roles)))
            or set(roles) - (CLASSES.keys() - {"G"})
        ):
            raise ValueError(f"Missing retention reason or invalid classification for {name}")
        imports = graph.get(name, {}).get("imports", [])
        if "C" not in roles and any(
            p.startswith("src/beta_engine/infrastructure/db/saved_v2_") for p in imports
        ):
            raise ValueError(f"Saved v2 classification must retain legacy compatibility for {name}")
    return review["records"]


def build(root: Path, timing_file: Path | None, review: Path | None) -> dict:
    revision = checkout(root)
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    tracked = set(paths.decode().rstrip("\0").split("\0"))
    if any((root / p).is_symlink() or not (root / p).is_file() for p in tracked):
        raise ValueError("A complete checkout of regular files is required")
    workflows = {
        p: describe_workflow((root / p).read_text(encoding="utf-8"), tracked)
        for p in sorted(tracked)
        if p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml"))
    }
    graph, runtime = inspect_sources(root, tracked)
    notes = read_review(review, revision, graph, workflows)
    collection, cases, critical, vitest = collect_cases(root, tracked, graph)
    modules = build_modules(graph, workflows, collection, cases, vitest, notes)
    result = {
        "schema": VERSION,
        "revision": revision,
        "classes": CLASSES,
        "retention_basis": RETAIN,
        "runtime": {
            **runtime,
            "python": platform.python_version(),
            "system": platform.system(),
            "architecture": platform.machine(),
            "pyyaml": version("PyYAML"),
            "pytest": collection["pytest"],
            "vitest": collection["vitest"],
            "lock_sha256": {
                p: sha256((root / p).read_bytes()).hexdigest()
                for p in (".github/requirements/fast-ci-linux.lock.txt", "web/package-lock.json")
            },
        },
        "testpaths": collection["testpaths"],
        "modules": modules,
        "workflows": workflows,
        "collection_sites": collection_sites(workflows),
        "web_scripts": read_json(root / "web/package.json")["scripts"],
        "fixtures": collection["providers"],
        "calendar_plan": collection["calendar_plan"],
        "overlap": overlap(graph, collection),
        "graph": graph,
        "timings": attach_durations(root, modules, critical, timing_file),
    }
    if checkout(root) != revision:
        raise ValueError("Source revision changed during collection")
    return result


def summary(data: dict) -> dict:
    rows = data["modules"].values()
    counts = Counter(row["kind"] for row in rows)
    cases = Counter()
    for row in rows:
        cases[row["kind"]] += len(row["cases"])
    critical = [row for row in rows if "critical_seconds" in row]
    markers = Counter()
    for row in rows:
        markers.update(row["markers"])
    labels = Counter(
        (path, case["name"], case["location"]["line"], case["location"]["column"])
        for path, row in data["modules"].items()
        if row["kind"] == "vitest"
        for case in row["cases"]
    )
    return {
        "modules": dict(counts),
        "cases": dict(cases),
        "all_pytest_markers": dict(markers),
        "graph_paths": len(data["graph"]),
        "reviewed_modules": sum(bool(row["review"]) for row in rows),
        "reviewed_workflows": sum(bool(row["review"]) for row in data["workflows"].values()),
        "fixture_providers": len(data["fixtures"]),
        "vitest_repeated_label_locations": sum(n > 1 for n in labels.values()),
        "nodes_with_possible_fixtures": sum(
            "possible_fixtures" in case for row in rows if row["kind"] == "pytest" for case in row["cases"]
        ),
        "default_critical": sum(row["markers"]["pr_critical"] for row in critical),
        "default_critical_modules": len(critical),
        "modules_with_observed_phases": sum(
            row["critical_seconds"]["observed_phases"] is not None for row in critical
        ),
        "modules_with_matching_estimate_count": sum(
            row["critical_seconds"]["estimated_phases"] is not None for row in critical
        ),
        "outside_default": sum(
            len(row["cases"])
            for path, row in data["modules"].items()
            if data["graph"][path].get("default_testpath") is False
        ),
        "workflows": len(data["workflows"]),
        "jobs_before_matrix": sum(len(w["jobs"]) for w in data["workflows"].values()),
        "module_roles": dict(Counter(role for row in rows for role in row["roles"])),
        "pytest_roles": dict(
            Counter(role for row in rows if row["kind"] == "pytest" for role in row["roles"])
        ),
        "uncollected_definitions": len(data["overlap"]["uncollected_definitions"]),
        "repeated_body_groups": len(data["overlap"]["repeated_bodies"]),
    }


def manifest(data: dict, raw: bytes) -> dict:
    report = {key: data[key] for key in ("schema", "revision", "runtime", "timings")}
    report.update(counts=summary(data), json_sha256=sha256(raw).hexdigest())
    return report


def write(data: dict, output: Path) -> None:
    raw = json.dumps(
        data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()
    report = manifest(data, raw)
    output.mkdir(parents=True, exist_ok=False)
    (output / "inventory.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    (output / "summary.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def case_details(data: dict, identity: str) -> dict:
    path, _, suffix = identity.partition("::")
    row = data["modules"].get(path)
    if row and row["kind"] in {"pytest", "vitest"}:
        for case in row["cases"]:
            if row["kind"] == "vitest" and str(case["ordinal"]) == suffix:
                return {
                    "revision": data["revision"],
                    "path": path,
                    "case": case,
                    "mock_lines": data["graph"][path]["mock_lines"],
                }
            if case.get("id") == identity:
                origin, symbol = case["definition"].split("::")
                keys = set(case["fixtures"].values()) | set(case.get("possible_fixtures", {}).values())
                return {
                    "revision": data["revision"],
                    "case": case,
                    "contract": data["graph"][origin]["contracts"][symbol],
                    "providers": {k: data["fixtures"][k] for k in sorted(keys) if k in data["fixtures"]},
                    "calendar_components": sorted(
                        name for name, spec in data["calendar_plan"].items() if identity in spec["selectors"]
                    ),
                }
    raise ValueError(f"No collected case for {identity}")


def show(directory: Path, path: str) -> dict:
    report = read_json(directory / "summary.json")
    raw = gzip.decompress((directory / "inventory.json.gz").read_bytes())
    data = json.loads(raw)
    if report["schema"] != VERSION or report != manifest(data, raw):
        raise ValueError("Inventory digest or version mismatch")
    if "::" in path:
        return case_details(data, path)
    if path in data["workflows"]:
        return {"revision": data["revision"], "workflow": data["workflows"][path]}
    graph = data["graph"]
    if path not in graph:
        raise ValueError(f"No source or workflow record for {path}")
    module = data["modules"].get(path)
    bases = []
    if module:
        bases = [data["retention_basis"][role] for role in module["roles"]]
        if review := module.get("review"):
            bases = [review["keep"]]
    return {
        "revision": data["revision"],
        "module": module,
        "retention_reasons": bases,
        "direct": graph[path],
        "indirect": sorted(closure(graph, path) - dependencies(graph[path])),
        "referenced_by": sorted(p for p, facts in graph.items() if path in dependencies(facts)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("build", help="Collect trusted code into a new output directory")
    create.add_argument("--root", type=Path, default=Path.cwd())
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--review", type=Path)
    create.add_argument("--timings", type=Path)
    query = commands.add_parser("show", help="Read a path, pytest node ID or Vitest file::ordinal")
    query.add_argument("directory", type=Path)
    query.add_argument("path")
    args = parser.parse_args()
    if args.action == "build":
        if args.output.exists():
            parser.error("Choose a fresh output directory")
        write(build(args.root.resolve(), args.timings, args.review), args.output)
    else:
        print(json.dumps(show(args.directory, args.path), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
