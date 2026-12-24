"""Expand only repository keys for the internal, unapproved seed component reviews."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "docs/coordination/packages/ATP_Q16_REVIEW_SCOPE.json"
EXTENSION = SCOPE.with_name("ATP_SEED_REVIEW_EXTENSION.json")
LEGACY = "qualification-seeding-review-scope.v1"
EXTENDED = "qualification-seeding-review-scope.v2"
# Each tuple gives Main, qualification sections, and independent candidate count.
EXPECTED = {
    LEGACY: ((28, 4, 103), (32, 4, 67)),
    EXTENDED: ((32, 6, 3), (48, 4, 1), (48, 6, 2), (56, 7, 8), (96, 12, 18)),
}


def profile_paths(commit, year):
    folder = f"docs/data/tennis_research/seasons/{year}/profiles"
    paths = subprocess.check_output(
        ["git", "ls-tree", "--name-only", f"{commit}:{folder}"], cwd=ROOT, text=True,
    )
    return sorted(name for name in paths.splitlines() if name.endswith(".md"))


def _components(packet):
    if (packet["schema"] not in EXPECTED
            or packet["approval"] is not False or packet["distribution"] is not False
            or packet["status"] != "draft-evidence-only"):
        raise ValueError("This tool only expands unapproved review candidates")
    expected = {}
    counts = {}
    for main, sections, count in EXPECTED[packet["schema"]]:
        name = f"q{4*sections}-main{main}-seed-layers"
        capacity = 1 << (main - 1).bit_length()
        expected[name] = {
            "id": name, "revision": 1, "policy": "template-count.v2",
            "qualification_seed_count": sections * 2, "qualification_sections": [4] * sections,
            "main_entrants": main, "main_physical_capacity": capacity, "main_seed_count": capacity // 4,
        }
        counts[name] = count
    items = packet["components"]
    actual = {item["id"]: item for item in items}
    if len(actual) != len(items) or json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("Unexpected seed component or revision")
    return counts


def _groups(packet, source, counts):
    if packet["schema"] == LEGACY:
        return {c["id"]: source["main" + str(c["main_entrants"])] for c in packet["components"]}
    groups = source["indices"]
    if not groups or groups.keys() - counts.keys():
        raise ValueError("Unknown component in scope")
    return groups


def resolve_scope(packet, read_paths=profile_paths):
    counts = _components(packet)
    rows = []
    seen = set()
    for source in packet["sources"]:
        year, commit = source["year"], source["commit"]
        if not re.fullmatch("[0-9a-f]{40}", commit) or not 2000 <= year <= 2026 or year in seen:
            raise ValueError("Expected distinct years and immutable repository commits")
        seen.add(year)
        files = read_paths(commit, year)
        if len(files) != source["profiles"] or sorted(set(files)) != files:
            raise ValueError("Unexpected profile tree")
        taken = set()
        for name, indices in _groups(packet, source, counts).items():
            for index in indices:
                if type(index) is not int or not 1 <= index <= len(files) or index in taken:
                    raise ValueError("Invalid or duplicate review key")
                taken.add(index)
                rows.append({
                    "candidate": f"{year}/{files[index-1][:-3]}", "commit": commit,
                    "component": name, "revision": 1,
                })
    if Counter(row["component"] for row in rows) != counts:
        raise ValueError("Unexpected candidate scope")
    return rows


def combined_scope(original, extension, read_paths=profile_paths):
    if (original["schema"], extension["schema"]) != (LEGACY, EXTENDED):
        raise ValueError("Expected both seed scopes")
    pins = {s["year"]: (s["commit"], s["profiles"]) for s in original["sources"]}
    if any(pins.get(s["year"]) != (s["commit"], s["profiles"]) for s in extension["sources"]):
        raise ValueError("Conflicting annual source")
    rows = resolve_scope(original, read_paths) + resolve_scope(extension, read_paths)
    if len({r["candidate"] for r in rows}) != len(rows):
        raise ValueError("Candidate assigned to two seed components")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-seed-scopes", action="store_true")
    parser.add_argument("--summary", action="store_true", help="Only aggregate counts, suitable for CI")
    args = parser.parse_args()
    base = json.loads(SCOPE.read_text(encoding="utf-8"))
    if args.all_seed_scopes:
        rows = combined_scope(base, json.loads(EXTENSION.read_text(encoding="utf-8")))
    else:
        rows = resolve_scope(base)
    if args.summary:
        print(f"Resolved {len(rows)} unique repository keys across {len({r['component'] for r in rows})} components")
    else:
        print(json.dumps(rows, indent=2))
