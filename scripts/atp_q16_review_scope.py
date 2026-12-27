"""Expand only repository keys for the internal, unapproved seed component reviews."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "scripts/atp_review_inputs/ATP_Q16_REVIEW_SCOPE.json"
EXTENSION = SCOPE.with_name("ATP_SEED_REVIEW_EXTENSION.json")
LEGACY = "qualification-seeding-review-scope.v1"
EXTENDED = "qualification-seeding-review-scope.v2"
# The two independently recorded Git blobs at 040d897e. A new review
# population needs its own explicit pin, even if all counts stay the same.
REVIEW_BLOBS = {
    LEGACY: "df47ddd245cd9c78618983ab9e0b4cce65caf833",
    EXTENDED: "1aa63ddfa32caebd4900f03ae5b8770fe84f0a19",
}
# Each tuple gives Main, qualification sections, and independent candidate count.
EXPECTED = {
    LEGACY: ((28, 4, 103), (32, 4, 67)),
    EXTENDED: ((32, 6, 3), (48, 4, 1), (48, 6, 2), (56, 7, 8), (96, 12, 18)),
}


def _pinned_packet(path, schema):
    # Read once. Normalize checkout line endings before comparing Git blobs.
    data = path.read_text(encoding="utf-8").encode("utf-8")
    blob = subprocess.check_output(["git", "hash-object", "--stdin"], input=data, cwd=ROOT).decode().strip()
    if blob != REVIEW_BLOBS[schema]:
        raise ValueError("Seed scope differs from its pinned draft")
    return json.loads(data)


def profile_paths(commit, year):
    folder = f"docs/data/tennis_research/seasons/{year}/profiles"
    paths = subprocess.check_output(
        ["git", "ls-tree", "--name-only", f"{commit}:{folder}"], cwd=ROOT, text=True,
    )
    return sorted(name for name in paths.splitlines() if name.endswith(".md"))


def _draft_schema(packet):
    schema = packet.get("schema")
    if (not isinstance(schema, str) or schema not in EXPECTED
            or packet.get("approval") is not False or packet.get("distribution") is not False
            or packet.get("status") != "draft-evidence-only"):
        raise ValueError("This tool only expands unapproved review candidates")
    return schema


def _seed_component(main, sections):
    capacity = 1 << (main - 1).bit_length()
    return {
        "id": f"q{4*sections}-main{main}-seed-layers", "revision": 1, "policy": "template-count.v2",
        "qualification_seed_count": sections * 2, "qualification_sections": [4] * sections,
        "main_entrants": main, "main_physical_capacity": capacity, "main_seed_count": capacity // 4,
    }


def _components(packet):
    expected = {}
    counts = {}
    for main, sections, count in EXPECTED[_draft_schema(packet)]:
        component = _seed_component(main, sections)
        expected[component["id"]] = component
        counts[component["id"]] = count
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


def _year_candidates(groups, files, year, commit):
    taken = set()
    for name, indices in groups.items():
        for index in indices:
            if type(index) is not int or not 1 <= index <= len(files) or index in taken:
                raise ValueError("Invalid or duplicate review key")
            taken.add(index)
            yield {
                "candidate": f"{year}/{files[index-1][:-3]}", "commit": commit,
                "component": name, "revision": 1,
            }


def _source_candidates(packet, source, counts, read_paths):
    year, commit = source["year"], source["commit"]
    files = read_paths(commit, year)
    if len(files) != source["profiles"] or sorted(set(files)) != files:
        raise ValueError("Unexpected profile tree")
    return _year_candidates(_groups(packet, source, counts), files, year, commit)


def _annual_pins(packet):
    pins = {}
    for source in packet["sources"]:
        year, commit, profiles = source.get("year"), source.get("commit"), source.get("profiles")
        valid_year = type(year) is int and 2000 <= year <= 2026 and year not in pins
        valid_commit = isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit)
        if not valid_year or not valid_commit:
            raise ValueError("Expected distinct years and immutable repository commits")
        if type(profiles) is not int or profiles < 0:
            raise ValueError("Unexpected profile tree size")
        pins[year] = (commit, profiles)
    return pins


def _expand(packet, counts, read_paths):
    rows = []
    for source in packet["sources"]:
        rows.extend(_source_candidates(packet, source, counts, read_paths))
    if Counter(row["component"] for row in rows) != counts:
        raise ValueError("Unexpected candidate scope")
    return rows


def resolve_scope(packet, read_paths=profile_paths):
    counts = _components(packet)
    _annual_pins(packet)
    return _expand(packet, counts, read_paths)


def combined_scope(original, extension, read_paths=profile_paths):
    if (original["schema"], extension["schema"]) != (LEGACY, EXTENDED):
        raise ValueError("Expected both seed scopes")
    base_counts, extra_counts = _components(original), _components(extension)
    pins, extra = _annual_pins(original), _annual_pins(extension)
    if extra.items() - pins.items():
        raise ValueError("Conflicting annual source")
    rows = _expand(original, base_counts, read_paths) + _expand(extension, extra_counts, read_paths)
    if len({r["candidate"] for r in rows}) != len(rows):
        raise ValueError("Candidate assigned to two seed components")
    return rows


def _assignment_key(name, revision):
    # Tuple keys otherwise conflate True, 1 and 1.0, silently giving these rows the same digest.
    if not isinstance(name, str) or type(revision) is not int:
        raise ValueError("Invalid seed assignment key")
    return name, revision


def _component_groups(packets):
    groups = {}
    for packet in packets:
        for component in packet["components"]:
            key = _assignment_key(component["id"], component["revision"])
            if key in groups:
                raise ValueError("Duplicate seed component")
            groups[key] = {"component": component, "members": []}
    return groups


def component_digests(packets, rows):
    """Fingerprint each complete draft component and its exact expanded roster."""
    groups = _component_groups(packets)
    seen = set()
    for row in sorted(rows, key=lambda r: r["candidate"]):
        key = _assignment_key(row["component"], row["revision"])
        if key not in groups or row["candidate"] in seen:
            raise ValueError("Unknown or duplicate seed assignment")
        seen.add(row["candidate"])
        groups[key]["members"].append([row["candidate"], row["commit"]])
    for (name, revision), payload in sorted(groups.items()):
        data = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        yield name, revision, len(payload["members"]), sha256(data).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-seed-scopes", action="store_true")
    parser.add_argument("--summary", action="store_true", help="Only aggregate counts and component digests, suitable for CI")
    args = parser.parse_args()
    base = _pinned_packet(SCOPE, LEGACY)
    packets = [base]
    if args.all_seed_scopes:
        packets.append(_pinned_packet(EXTENSION, EXTENDED))
        rows = combined_scope(*packets)
    else:
        rows = resolve_scope(base)
    if args.summary:
        print(f"Resolved {len(rows)} unique repository keys across {len({r['component'] for r in rows})} components")
        for name, revision, count, digest in component_digests(packets, rows):
            print(f"Draft {name} revision={revision} keys={count} sha256={digest}")
    else:
        print(json.dumps(rows, indent=2))
