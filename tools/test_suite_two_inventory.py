"""Read-only inventory of pytest collection and test ownership on an exact commit."""

import ast
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from time import perf_counter

import pytest

from tools.run_pr_critical_shard import MODULE_SECONDS, assign_modules

OUT = Path("test-suite-audit")
OUT.mkdir(exist_ok=True)
BASE = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
TEST_FILES = sorted(Path("tests").rglob("test_*.py"))
VENUES = ("api", "application", "domain", "infrastructure", "tools")


class Inventory:
    def pytest_collection_finish(self, session):
        self.items = [
            (
                case.nodeid,
                case.path.relative_to(Path.cwd()).as_posix(),
                case.originalname or case.name,
                tuple(sorted({mark.name for mark in case.iter_markers()})),
                tuple(sorted(set(case.fixturenames))),
            )
            for case in session.items
        ]


def node_name(node):
    if isinstance(node, ast.Call):
        return node_name(node.func)
    if isinstance(node, ast.Attribute):
        return f"{node_name(node.value)}.{node.attr}".lstrip(".")
    return node.id if isinstance(node, ast.Name) else ""


def has_mutable_or_interaction(node):
    calls = [node_name(child.func).split(".")[-1] for child in ast.walk(node) if isinstance(child, ast.Call)]
    return any(name in {"ApiServer", "_restart", "create_app", "sqlite3", "connect", "execute",
                        "save_tour", "_http", "_request", "monkeypatch", "setattr", "patch"}
               for name in calls)


def static_inventory():
    bodies = defaultdict(list)
    calls = Counter()
    fixture_defs = []
    skipped = []
    syntax_functions = 0
    for path in sorted(Path("tests").rglob("*.py")):
        tree = ast.parse(path.read_bytes(), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            decorators = {node_name(d) for d in node.decorator_list}
            if "pytest.fixture" in decorators or "fixture" in decorators:
                fixture_defs.append((path.as_posix(), node.lineno, node.name,
                                     [ast.unparse(d) for d in node.decorator_list]))
            if not node.name.startswith("test_"):
                continue
            syntax_functions += 1
            if any(d.endswith((".skip", ".skipif", ".xfail")) for d in decorators):
                skipped.append((path.as_posix(), node.lineno, node.name,
                                [ast.unparse(d) for d in node.decorator_list if node_name(d).endswith((".skip", ".skipif", ".xfail"))]))
            for child in ast.walk(node):
                if isinstance(child, ast.Call):
                    last = node_name(child.func).split(".")[-1]
                    if last in {"ApiServer", "_restart", "_prepared_pair", "ready", "setup",
                                "setup_run", "create_app", "save_tour", "copy_database", "TestClient"}:
                        calls[last] += 1
            statements = node.body
            if statements and isinstance(statements[0], ast.Expr) and isinstance(statements[0].value, ast.Constant):
                if isinstance(statements[0].value.value, str):
                    statements = statements[1:]
            if not any(isinstance(child, ast.Assert) for child in ast.walk(node)):
                continue
            signature = [ast.dump(node.args), *[ast.dump(item) for item in node.decorator_list],
                         *[ast.dump(statement) for statement in statements]]
            digest = sha256("\n".join(signature).encode()).hexdigest()
            bodies[digest].append((path.as_posix(), node.lineno, node.name, has_mutable_or_interaction(node)))

    matches = sorted((entries for entries in bodies.values()
                      if len({match[0] for match in entries}) > 1),
                     key=lambda entries: (-len(entries), entries[0]))
    return calls, fixture_defs, skipped, syntax_functions, matches


def workflow_inventory():
    names = defaultdict(set)
    tracked = sorted(Path(".github/workflows").glob("*.y*ml"))
    for workflow in tracked:
        text = workflow.read_text(encoding="utf-8")
        for path in re.findall(r"(?<![\w./])tests/(?:[\w-]+/)*[\w-]+\.py", text):
            if Path(path).exists():
                names[path].add(workflow.name)
    return {path: sorted(lanes) for path, lanes in sorted(names.items())}, len(tracked)


plugin = Inventory()
started = perf_counter()
result = pytest.main(["--collect-only", "-qq", "--disable-warnings", "-o", "addopts="], plugins=[plugin])
collection_seconds = round(perf_counter() - started, 3)
if result != pytest.ExitCode.OK:
    raise SystemExit(result)
with (OUT / "cases.tsv").open("w", newline="", encoding="utf-8") as file:
    rows = csv.writer(file, delimiter="\t")
    rows.writerow(("nodeid", "path", "function", "effective_marks", "fixture_closure"))
    for nodeid, path, name, marks, fixtures in plugin.items:
        rows.writerow((nodeid, path, name, ",".join(marks), ",".join(fixtures)))
marks = Counter(mark for _, _, _, case_marks, _ in plugin.items for mark in case_marks)
areas = Counter(path.split("/")[1] if path.count("/") >= 2 else "(root)" for _, path, *_ in plugin.items)
fixtures = Counter(fixture for _, _, _, _, closure in plugin.items for fixture in closure)
critical = Counter(path for _, path, _, case_marks, _ in plugin.items if "pr_critical" in case_marks)
workers = assign_modules(critical, 5)
calls, fixture_defs, skipped, funcs, duplicates = static_inventory()
lanes, workflow_count = workflow_inventory()
historical_weights = {path: MODULE_SECONDS[path] for path in critical if path in MODULE_SECONDS}
candidate = [
    path for path in critical
    if re.search(r"global_slots|native_(two_editions|two_signed_seasons|four_editions|one_edition|overlapping)|calendar_tour_save_fast_path", path)
]
full = {
    "source_sha": BASE,
    "collected": len(plugin.items),
    "collection_seconds": collection_seconds,
    "test_files": len(TEST_FILES),
    "python_files_in_tests": len(list(Path("tests").rglob("*.py"))),
    "collected_modules": len({path for _, path, *_ in plugin.items}),
    "python_test_functions": funcs,
    "areas": dict(areas.most_common()),
    "markers": dict(marks.most_common()),
    "unmarked_cases": sum(not case[3] for case in plugin.items),
    "fixture_definitions": len(fixture_defs),
    "fixture_closure": fixtures.most_common(16),
    "setup_call_sites": dict(calls.most_common()),
    "critical_modules": len(critical),
    "critical_known_timing_modules": len(historical_weights),
    "shards": [{"index": index, "modules": len(paths), "cases": sum(critical[path] for path in paths),
                "estimated_seconds": sum(max(critical[path], historical_weights.get(path, 0)) for path in paths)}
               for index, paths in enumerate(workers)],
    "static_skip_xfail_functions": len(skipped),
    "cross_file_exact_body_clusters": len(duplicates),
    "cross_file_exact_body_functions": sum(map(len, duplicates)),
    "top_exact_body_matches": duplicates[:7],
    "workflows": workflow_count,
    "literal_test_modules_referenced_by_workflows": len(lanes),
    "literal_test_modules_in_mult_workflows": sum(len(uses) > 1 for uses in lanes.values()),
    "top_workflow_overlap": sorted(lanes.items(), key=lambda row: (-len(row[1]), row[0]))[:10],
    "gen2_review_candidates": sorted(candidate),
}
(OUT / "summary.json").write_text(json.dumps(full, indent=2) + "\n", encoding="utf-8")
for name, data in (("duplicates", duplicates), ("skips", skipped), ("fixtures", fixture_defs),
                   ("workflow-module-refs", lanes), ("critical-partitions", [sorted(paths) for paths in workers])):
    (OUT / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print("AUDIT_JSON " + json.dumps(full, separators=(",", ":"), ensure_ascii=False))
