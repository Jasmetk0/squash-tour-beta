"""Private provenance extraction. Read two Git snapshots. Do not execute a test."""

from __future__ import annotations

import ast
import json
from collections import Counter

from compare import FIFA, module_audit

from scripts.profile_native_week_ab import digest, git, require

BASELINE = "642e209574408af660c8c44713e6e6133812aad9"
TRIAL = "673ee8a950fe8da3b01de5cf6e1dff606ac16293"
MODULE = FIFA.split("::")[0]
WORKFLOW = ".github/workflows/earth-full-stack-acceptance.yml"
SMOKE = (
    f"{MODULE}::test_earth_package_survives_real_run_generation_weeks_reopen_and_forks"
)
CONTROLS = {
    None: "shared",
    "continue_fork": "critical_only",
    "weeks >= 3": "smoke_only",
}
SECTIONS = (
    (98, 126, "Real package preview, confirmation and durable draft Save"),
    (
        138,
        181,
        "Qatar cohort weighting, historical years, and rejection of flattened 2026 values",
    ),
    (
        211,
        227,
        "Authoritative week position and empty-week completion with zero competitive matches",
    ),
    (
        240,
        259,
        "Transition dates, rolled-back preview equality and explicit confirmation",
    ),
    (310, 311, "250-country Run-owned projection"),
    (
        331,
        341,
        "Pool size, population years, representation and complete preview replay",
    ),
    (358, 371, "Run-owned world preview and adoption for the selected package"),
    (386, 386, "Publish the initial ranking against its expected fingerprint"),
    (
        406,
        424,
        "Source progression with authoring package absent and complete initial/final sporting cohorts",
    ),
    (431, 431, "At least one changed player attribute after three weeks"),
    (
        444,
        463,
        "Reopen against original SQLite data and compare country identity, adopted world and current week",
    ),
    (480, 491, "New fork and HEAD at the same sporting position"),
    (
        520,
        532,
        "Independent owner fingerprints, matching player states, receipts and events",
    ),
    (546, 553, "Durable continuation revision and real progression in the target"),
    (564, 580, "Target-only sporting records and one extra target event"),
    (588, 589, "Current target history points at the continuation Save"),
    (592, 593, "Source position remains identical after target work"),
)


def read(pin):
    module = ast.parse(git("show", f"{pin}:{MODULE}"))
    parents = {
        child: node for node in ast.walk(module) for child in ast.iter_child_nodes(node)
    }
    sites = []
    for node in ast.walk(module):
        if not isinstance(node, ast.Assert):
            continue
        guard = None
        owner = parents[node]
        while not isinstance(owner, ast.FunctionDef):
            if isinstance(owner, ast.If):
                require(guard is None, "Unexpected nested guard")
                guard = ast.unparse(owner.test)
            owner = parents[owner]
        sites.append((node.lineno, owner.name, CONTROLS[guard], ast.dump(node)))
    return sorted(sites)


def group(first, last, contract, sites):
    selected = [(a, b) for a, b in sites if first <= b[0] <= last]
    require(bool(selected), "Empty group")
    scope = {a[2] for a, b in selected}
    require(len(scope) == 1, "Mixed scope")
    return {
        "contract": contract,
        "scope": scope.pop(),
        "functions": sorted({a[1] for a, b in selected}),
        "baseline_lines": [a[0] for a, b in selected],
        "trial_lines": [b[0] for a, b in selected],
        "ordered_assertions_sha256": digest([a[3] for a, b in selected]),
    }


def audit():
    module = module_audit(BASELINE, TRIAL)
    pairs = list(zip(read(BASELINE), read(TRIAL), strict=True))
    require(all(a[1:] == b[1:] for a, b in pairs), "Assertion owner or guard changed")
    by_scope = Counter(a[2] for a, b in pairs)
    require(
        by_scope == {"shared": 57, "critical_only": 11, "smoke_only": 1},
        "Unexpected scope",
    )
    rows = [group(start, end, name, pairs) for start, end, name in SECTIONS]
    require(
        [n for r in rows for n in r["trial_lines"]] == [b[0] for a, b in pairs],
        "Lost assertion",
    )
    return {
        "baseline": BASELINE,
        "trial": TRIAL,
        "path": MODULE,
        "module_ast_after_undo_sha256": module["restored_module_ast_sha256"],
        "assertion_scope_counts": dict(by_scope),
        "interpretation": "Static assertion sites with identical owning function and guard. A site may run repeatedly. Imported helpers and the separate cold process have additional checks. This is not a dynamic coverage count.",
        "inputs": {
            "generation": "Gen I, Saved v1 inline",
            "critical_only": {
                "node": FIFA,
                "players": 8,
                "source_weeks": 1,
                "fork_weeks": 1,
            },
            "smoke_only": {
                "nodes": [f"{SMOKE}[{world}]" for world in ("fifa_earth", "atp_earth")],
                "players": 1000,
                "source_weeks": 3,
                "fork_weeks": 0,
                "workflow": WORKFLOW,
                "workflow_blob": git("rev-parse", f"{BASELINE}:{WORKFLOW}"),
                "triggers": [
                    "workflow_dispatch",
                    "non-draft pull request matching this workflow path",
                ],
            },
            "seed": 2000071,
            "shared_setup": "Real HTTP and SQLite, private world packages, source events removed from weeks 1 through 3 before application",
        },
        "method": "Order each module's ast.Assert by line number and require equality of ast.dump, function name and nearest ast.If test. Each digest signs the ordered JSON array of ast.dump strings for this group.",
        "groups": rows,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
