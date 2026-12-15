"""Pinned static code review joined to an existing inventory, never used for selection."""

from __future__ import annotations

import gzip
from collections import Counter
from hashlib import sha256

from .anchors import SOURCE, require_evidence, verify_sources
from .catalog import CLASSES
from .paths import Workspace, parse_json, read_regular

INVENTORY = "bf1eddcd238a8de55510f2ab443cc0af10eece740eb69d25850ec7524042b6c2"
ARCHIVE = "e53c662c3039f970da90164243b506e4639220256a7455fb9fb6088a39717c98"
TECHNOLOGIES = ("gen2", "gen1", "saved_v2", "mixed", "shared", "web", "tooling", "unresolved")
MECHANISMS = ("migration-runtime", "live-store", "isolated-storage", "subprocess-codec", "component", "synthetic")


def add_command(commands) -> None:
    query = commands.add_parser("review", help="Inspect the audited baseline with its source citations")
    query.add_argument("identity", nargs="?", help="Module, workflow or collected ID")
    query.add_argument("--role", choices=sorted(CLASSES), help="List entries for this role")
    query.add_argument("--technology", choices=TECHNOLOGIES, help="List entries for this technology")
    query.add_argument("--mechanism", choices=MECHANISMS, help="List Gen II cases by exercised mechanism")
    query.add_argument("--verify-source", action="store_true", help="Read the audited commit via local Git")


def _validate_contract(name: str, record: dict) -> None:
    require_evidence(record["evidence"]["path"] == name, f"Incorrect source binding for {name}")
    require_evidence(record["component"]["path"] != name, f"Self-reference for {name}")
    require_evidence(bool(record["contract"].strip()), f"Missing contract for {name}")
    require_evidence(bool(record["keep"].strip()), f"Missing boundary for {name}")


def _gen2_modules(modules: dict, rows: dict) -> set[str]:
    return {p for p, module in modules.items() if module["kind"] == "pytest" and "A" in rows[p]["roles"]}


def _node_ids(data: dict, records: dict) -> set[str]:
    modules = data["modules"]
    audited = _gen2_modules(modules, records)
    original = _gen2_modules(modules, modules)
    require_evidence(audited == original, "Gen II module roster differs from the fixed inventory")
    return {case["id"] for path in original for case in modules[path]["cases"]}


def validate(review: dict, data: dict) -> None:
    require_evidence(review["schema"] == "squash.source-review.v1", "Review schema differs")
    require_evidence(review["revision"] == data["revision"], "Review revision differs")
    require_evidence(review["revision"]["sha"] == SOURCE, "Review requires the exact source")
    require_evidence(review["inventory_sha256"] == INVENTORY, "Review requires the exact inventory")
    records = review["records"]
    require_evidence(set(records) == set(data["modules"]) | set(data["workflows"]), "Review coverage differs")
    for name, row in records.items():
        _validate_contract(name, row)
        require_evidence(row["technology"] in TECHNOLOGIES, f"Unknown technology for {name}")
    require_evidence(set(review["nodes"]) == _node_ids(data, records), "Gen II node review differs")
    for node, row in review["nodes"].items():
        _validate_contract(node.partition("::")[0], row)
        require_evidence(row["mechanism"] in MECHANISMS, f"Unknown mechanism for {node}")


def read(workspace: Workspace, data: dict) -> dict:
    raw = read_regular(workspace.repository, workspace.committed / "source-review.json.gz")
    if sha256(raw).hexdigest() != ARCHIVE:
        raise ValueError("Source review digest differs")
    review = parse_json(gzip.decompress(raw))
    validate(review, data)
    cross = read_regular(workspace.repository, workspace.committed / "relevance-cross.json")
    require_evidence(sha256(cross).hexdigest() == review["cross_review_sha256"], "Cross-review digest differs")
    return review


def _selected(records: dict, role: str | None, technology: str | None) -> dict:
    return {
        path: row for path, row in records.items()
        if (not role or role in row["roles"]) and (not technology or technology == row["technology"])
    }


def _counts(records: dict) -> dict:
    return {
        "total": len(records),
        "technology": dict(Counter(row["technology"] for row in records.values())),
        "roles": {role: sum(role in row["roles"] for row in records.values()) for role in sorted(CLASSES)},
    }


def _lookup(identity: str, review: dict) -> dict:
    path = identity.partition("::")[0]
    require_evidence(path in review["records"], "Unknown reviewed identity")
    return {
        "source_review": review["records"][path],
        "node_reviews": {
            k: v for k, v in review["nodes"].items() if identity in (k, k.partition("::")[0])
        },
    }


def _summary(args, review: dict, data: dict) -> dict:
    selected = _selected(review["records"], args.role, args.technology)
    result = {}
    for group in ("modules", "workflows"):
        result[group] = _counts({p: r for p, r in selected.items() if p in data[group]})
    if args.role or args.technology:
        result["records"] = selected
    else:
        result["gen2_mechanisms"] = dict(Counter(row["mechanism"] for row in review["nodes"].values()))
    return result


def _mechanisms(args, review: dict) -> dict:
    require_evidence(args.identity is None, "Use a mechanism or an identity")
    selected = _selected(review["records"], args.role, args.technology)
    return {
        node: row for node, row in review["nodes"].items()
        if row["mechanism"] == args.mechanism and node.partition("::")[0] in selected
    }


def _differences(data: dict, records: dict) -> dict:
    modules = data["modules"]
    workflows = data["workflows"]
    return {
        "modules": sum(set(row["roles"]) != set(records[p]["roles"]) for p, row in modules.items()),
        "workflows": sum(row["review"]["roles"] != records[p]["roles"] for p, row in workflows.items()),
    }


def report(args, review: dict, data: dict, workspace: Workspace) -> dict:
    result = {
        "revision": review["revision"],
        "scope": (
            "Static evidence on a fixed baseline. Role and technology filters apply to the reviewed "
            "module or workflow. The nested inventory preserves the earlier classification. Only "
            "node_reviews describes an individual Gen II case. No execution, retirement or selection credit."
        ),
        "baseline_role_differences": _differences(data, review["records"]),
    }
    if args.verify_source:
        result["checked_source"] = verify_sources(workspace.repository, review)
    if args.mechanism:
        result["node_reviews"] = _mechanisms(args, review)
    elif args.identity is not None:
        require_evidence(not (args.role or args.technology), "Use one reviewed identity or choose filters")
        result.update(_lookup(args.identity, review))
    else:
        result.update(_summary(args, review, data))
    return result
