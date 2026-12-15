"""Join collection identities, static evidence and workflow references for review."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath

from .sources import recovery_call
from .workflows import command_index, watches, workflow_commands

CLASSES = {
    "A": "Gen II Core",
    "B": "Shared Engine and product rules",
    "C": "Legacy Compatibility including stock Gen I",
    "D": "Migration and Recovery",
    "E": "Extended Acceptance",
    "F": "Diagnostics and test infrastructure",
    "G": "Proven retirement or consolidation candidate",
    "U": "Unresolved, retain for review",
}

RETAIN = {
    "A": "Current internal ledger, inherited services and writer-specific evidence require separate checks.",
    "B": "Shared rules or product behavior can regress across multiple runtime paths.",
    "C": "Stock clients, historical careers, migration inputs and fallback still need their own evidence.",
    "D": "A successful normal run cannot establish recovery or historical continuity.",
    "E": "Boundary, scale, browser or platform conditions differ from short component runs.",
    "F": "Collection, tooling, acceptance and historical evidence need independent integrity checks.",
    "U": "No verified equivalent or safe exclusion is established.",
}


PREFIXES = {
    "A": ("src/beta_engine/experiment_gen2/", "src/beta_engine/api/gen2_admin.py"),
    "B": (
        "src/beta_engine/domain/",
        "src/beta_engine/application/",
        "src/beta_engine/core/",
        "web/src/",
        "src/beta_engine/infrastructure/world_",
        "tests/support/fax_reference.py",
    ),
    "C": (
        "src/beta_engine/infrastructure/db/",
        "src/beta_engine/api/routers/",
        "src/beta_engine/api/deps.py",
        "src/beta_engine/main.py",
    ),
    "E": ("tools/desktop/", "web/acceptance/"),
    "F": (
        "tools/",
        "scripts/",
        "web/scripts/",
        "src/beta_engine/diagnostics/",
        ".github/workflows/",
        "tests/support/atp_calendar_backfill.py",
    ),
}


def recovery_module(target: str) -> bool:
    return any(s in target for s in ("_restore", "_recovery", "verified_backup"))


def referenced_modules(facts: dict) -> set[str]:
    return set(facts["imports"]).union(facts.get("module_literals", []))


def imported_roles(facts: dict) -> dict[str, set[str]]:
    sources = referenced_modules(facts)
    clues = {
        role: {target for target in sources if target.startswith(prefixes)}
        for role, prefixes in PREFIXES.items()
    }
    clues["D"] = {target for target in sources if recovery_module(target)}
    return clues


def diagnostic_signals(path: str, facts: dict) -> set[str]:
    # A path literal in an audit or a workflow-wiring test cannot establish
    # that the corresponding production runtime was even imported.
    signals = {target for target in facts.get("references", []) if target.startswith(PREFIXES["F"])}
    if path.startswith(("scripts/", "tools/", "docs/diagnostics/")) and not path.startswith("tools/tests/"):
        signals.add("tooling or historical script")
    return signals


def recovery_signals(calls: set[str], routes: list[str]) -> set[str]:
    recovery = {call for call in calls if recovery_call(call)}
    recovery.update(route for route in routes if "/restore" in route)
    return recovery


def runtime_signals(facts: dict, marks: set[str]) -> dict[str, set[str]]:
    calls = set(facts.get("calls", []))
    stock = calls.intersection({"ApiServer", "save_tour", "create_app", "build_runtime"})
    if "BETA_ENGINE_NEW_RUN_SAVED_STORAGE" in facts.get("environment", []):
        stock.add("stock storage switch")
    recovery = recovery_signals(calls, facts.get("routes", []))
    extended = calls.intersection({"sync_playwright", "async_playwright"})
    if "long_season" in marks:
        extended.add("long_season")
    return {"C": stock, "D": recovery, "E": extended}


def source_roles(path: str, facts: dict, marks: set[str]) -> dict[str, list[str]]:
    """Module-level reference evidence, not a claim that every route ran."""
    clues = imported_roles(facts)
    clues["F"].update(diagnostic_signals(path, facts))
    for role, signals in runtime_signals(facts, marks).items():
        clues[role].update(signals)
    return {role: sorted(values) for role, values in clues.items() if values}


def provider_paths(facts: dict) -> list[str]:
    providers = set(facts["imports"] + facts.get("definitions", []) + facts.get("fixtures", []))
    return sorted(p for p in providers if p.startswith("tests/"))


def role_evidence(path: str, graph: dict, marks: set[str]) -> dict:
    facts = graph[path]
    evidence = source_roles(path, facts, marks)
    if evidence:
        return evidence
    # Some suites import only a server helper or re-export test functions.
    # Do not traverse all app imports, which would mark stock tests Gen II.
    for provider in provider_paths(facts):
        for role in source_roles(provider, graph[provider], set()):
            evidence.setdefault(role, []).append("via " + provider)
    return evidence


def check_calendar_plan(plan: dict, ids: set[str]) -> None:
    for name, component in plan.items():
        missing = set(component["selectors"]) - ids
        if missing:
            raise ValueError(f"Calendar component {name} has uncollected selectors {sorted(missing)}")


def validate_collection(collection: dict, ids: set[str]) -> None:
    if collection["skipped_collectors"]:
        raise ValueError(
            f"Skipped collectors preclude a complete inventory: {collection['skipped_collectors']}"
        )
    if not ids:
        raise ValueError("Empty pytest inventory")
    check_calendar_plan(collection["calendar_plan"], ids)


def fixture_paths(group: list, field: str, owner: str) -> list[str]:
    bindings = (provider for node in group for provider in node.get(field, {}).values())
    return sorted({p.partition("::")[0] for p in bindings if not p.startswith("@")} - {owner})


def pytest_links(path: str, group: list, roots: list[str]) -> dict:
    definitions = {node["definition"].partition("::")[0] for node in group}
    return {
        "definitions": sorted(definitions - {path}),
        "fixtures": fixture_paths(group, "fixtures", path),
        "possible_fixtures": fixture_paths(group, "possible_fixtures", path),
        "default_testpath": any(PurePosixPath(path).is_relative_to(root) for root in roots),
    }


def pytest_module(node: dict, graph: dict, seen: set[str]) -> str:
    """Check the defining symbol, but group re-exported cases by their collected ID."""
    identity = node["id"]
    source, symbol = node["definition"].split("::")
    if identity in seen or symbol not in graph[source]["contracts"]:
        raise ValueError(f"Duplicate or unresolved pytest identity {identity}")
    return identity.partition("::")[0]


def index_pytest(collection: dict, graph: dict, roots: list[str]) -> dict:
    by_module = defaultdict(list)
    ids = set()
    for node in collection["nodes"]:
        path = pytest_module(node, graph, ids)
        ids.add(node["id"])
        by_module[path].append(node)
    validate_collection(collection, ids)
    for path, group in by_module.items():
        graph[path].update(pytest_links(path, group, roots))
    return by_module


def critical_ids(nodes: list[dict]) -> list[str]:
    return [node["id"] for node in nodes if "pr_critical" in node["marks"]]


def critical_nodes(by_module: dict, graph: dict) -> dict[str, list[str]]:
    selection = {}
    for path, nodes in by_module.items():
        ids = critical_ids(nodes)
        if ids and graph[path]["default_testpath"]:
            selection[path] = ids
    return selection


def vitest_module(row: dict, web_root, tracked: set[str]) -> str:
    path = "web/" + PurePosixPath(row["file"]).relative_to(web_root).as_posix()
    if path not in tracked:
        raise ValueError(f"Untracked Vitest module {path}")
    if not row.get("location") or not row["name"]:
        raise ValueError(f"Missing Vitest source identity in {path}")
    return path


def index_vitest(rows: list, web_root, tracked: set[str]) -> dict:
    by_module = defaultdict(list)
    for row in rows:
        # A mixed it.each table can print the same label at the same line for
        # different inputs. Preserve the ordinal even when the titles match.
        path = vitest_module(row, web_root, tracked)
        group = by_module[path]
        group.append({"ordinal": len(group) + 1, "name": row["name"], "location": row["location"]})
    if not by_module:
        raise ValueError("Empty Vitest inventory")
    return by_module


def contract_bodies(graph: dict):
    for path, facts in graph.items():
        for symbol, decl in facts.get("contracts", {}).items():
            yield path + "::" + symbol, decl["body_sha256"]


def grouped_bodies(graph: dict, used: set[str]) -> tuple[dict, list[str]]:
    by_body = defaultdict(list)
    inactive = []
    for key, digest in contract_bodies(graph):
        if key in used:
            by_body[digest].append(key)
        else:
            inactive.append(key)
    repeated = {digest: sorted(group) for digest, group in by_body.items() if len(group) > 1}
    return repeated, sorted(inactive)


def overlap(graph: dict, collection: dict) -> dict:
    used = {n["definition"] for n in collection["nodes"]}
    repeated, inactive = grouped_bodies(graph, used)
    return {
        "uncollected_definitions": inactive,
        "scenario_calls": {
            path: calls for path, facts in graph.items() if (calls := facts.get("test_calls"))
        },
        "repeated_bodies": repeated,
        "proven_redundant": [],
    }


def declaration_sites(facts: dict, path: str) -> tuple[str, list, str]:
    """Report source sites separately from collected, parameterized instances."""
    if path.endswith(".test.mjs"):
        return "node:test declaration sites", facts["tests"], facts["tests"][0]["title"]
    declarations = facts.get("unittest_declarations")
    if not declarations:
        return "support or driver", [], ""
    instances = [
        {"definition": f"{path}::{symbol}", "line": decl["line"]} for symbol, decl in declarations.items()
    ]
    return "unittest declaration sites", instances, next(iter(declarations))


def module_cases(facts: dict, py_nodes: list, web_nodes: list, path: str) -> dict:
    if py_nodes:
        kind, instances = "pytest", py_nodes
        fallback = py_nodes[0]["definition"].split("::")[1].replace("_", " ")
    elif web_nodes:
        kind, instances = "vitest", web_nodes
        fallback = web_nodes[0]["name"]
    else:
        kind, instances, fallback = declaration_sites(facts, path)
    return {"kind": kind, "title_hint": facts.get("description") or fallback, "cases": instances}


def saved_v2_source(path: str) -> bool:
    return path.startswith("src/beta_engine/infrastructure/db/saved_v2_")


def storage_hint(path: str) -> str | None:
    if saved_v2_source(path):
        return "Saved v2 persistence"
    if not path.startswith("src/beta_engine/experiment_gen2/"):
        return None
    part = path.rpartition("/")[-1]
    if part.startswith(("runtime_l5", "l5", "k27")):
        return "L5 or K-27 reference"
    if part in {"l2.py", "runtime_l2.py"}:
        return "L2 reference"
    return None


def runtime_labels(roles: list[str]) -> set[str]:
    labels = {"A": "Gen II", "C": "stock Gen I or legacy interface"}
    hints = {labels[role] for role in roles if role in labels}
    if hints:
        return hints
    return {"shared product surface" if "B" in roles else "runtime unspecified"}


def technology_hints(facts: dict, roles: list[str], kind: str) -> list[str]:
    """Keep broad review roles and specific source signals separate."""
    hints = runtime_labels(roles)
    hints.update(label for path in referenced_modules(facts) if (label := storage_hint(path)))
    if kind == "vitest":
        hints.add("frontend Vitest")
    if facts.get("mock_lines"):
        hints.add("vi.mock or vi.doMock")
    return sorted(hints)


def collection_kind(command: dict) -> str | None:
    kind = command["kind"]
    if kind == "driver" and "tools/run_pr_critical_shard.py" in command["paths"]:
        return "critical driver"
    if kind not in {"pytest", "vitest", "embedded pytest"}:
        return None
    if command["paths"] or command["outside_tree"]:
        return None
    return kind


def collection_sites(workflows: dict) -> list:
    """Source pointers for broad dispatch commands absent from direct path indexes."""
    return [
        {**location, "kind": label, "line": command["line"]}
        for location, command in workflow_commands(workflows)
        if (label := collection_kind(command))
    ]


def plan_index(collection: dict) -> dict:
    plan = defaultdict(set)
    for name, component in collection["calendar_plan"].items():
        for node in component["selectors"]:
            plan[node.partition("::")[0]].add(name)
    return plan


@dataclass(frozen=True)
class CaseIndex:
    pytest: dict
    vitest: dict

    def includes(self, path: str) -> bool:
        if path.startswith("src/"):
            return False
        if path.startswith("web/src/"):
            return path in self.vitest or path.startswith("web/src/test/")
        return True

    def describe(self, path: str, graph: dict, reviewed: dict | None) -> dict:
        facts = graph[path]
        if path in self.vitest:
            facts["setup"] = ["web/vite.config.ts", "web/src/test/setup.ts"]
        py_nodes = self.pytest.get(path, [])
        marks = Counter(mark for node in py_nodes for mark in node["marks"])
        evidence = role_evidence(path, graph, set(marks))
        roles = list(reviewed["roles"]) if reviewed else sorted(evidence) or ["U"]
        details = module_cases(facts, py_nodes, self.vitest.get(path, []), path)
        return {
            **details,
            "markers": dict(marks),
            "review": reviewed,
            "roles": roles,
            "technology_hints": technology_hints(facts, roles, details["kind"]),
            "role_evidence": evidence,
            "recommendation": "retain",
        }

    def build_modules(self, graph: dict, workflows: dict, collection: dict, annotations: dict) -> dict:
        triggers = watches(workflows, set(graph))
        commands = command_index(workflows)
        plan = plan_index(collection)
        rows = {}
        for path in graph:
            if not self.includes(path):
                continue
            rows[path] = {
                **self.describe(path, graph, annotations.get(path)),
                "pr_path_watches": triggers[path],
                "command_sites": commands[path],
                "calendar_components": sorted(plan[path]),
            }
        for path, record in workflows.items():
            record["review"] = annotations.get(path)
        return rows
