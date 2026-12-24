"""Expand only repository keys for the internal, unapproved Q16 component reviews."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "docs/coordination/packages/ATP_Q16_REVIEW_SCOPE.json"


def profile_paths(commit, year):
    folder = f"docs/data/tennis_research/seasons/{year}/profiles"
    paths = subprocess.check_output(
        ["git", "ls-tree", "--name-only", f"{commit}:{folder}"], cwd=ROOT, text=True,
    )
    return sorted(name for name in paths.splitlines() if name.endswith(".md"))


def resolve_scope(packet, read_paths=profile_paths):
    if (packet["schema"] != "qualification-seeding-review-scope.v1"
            or packet["approval"] is not False or packet["distribution"] is not False
            or packet["status"] != "draft-evidence-only"):
        raise ValueError("This tool only expands unapproved review candidates")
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
        for component in packet["components"]:
            group = "main" + str(component["main_entrants"])
            for index in source[group]:
                if type(index) is not int or not 1 <= index <= len(files) or index in taken:
                    raise ValueError("Invalid or duplicate review key")
                taken.add(index)
                rows.append({
                    "candidate": f"{year}/{files[index-1][:-3]}", "commit": commit,
                    "component": component["id"], "revision": component["revision"],
                })
    if Counter(row["component"] for row in rows) != {
        "q16-main28-seed-layers": 103, "q16-main32-seed-layers": 67,
    }:
        raise ValueError("Unexpected candidate scope")
    return rows


if __name__ == "__main__":
    print(json.dumps(resolve_scope(json.loads(SCOPE.read_text(encoding="utf-8"))), indent=2))
