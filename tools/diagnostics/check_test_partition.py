"""Prove that a sharded regression ran every collected test exactly once, by test identity."""
import collections
import hashlib
import json
import sys
from pathlib import Path


def problems(manifests):
    """Compare the shards' selections with what they really executed."""
    if not manifests:
        return ["No shard manifest"]
    found = []
    first = manifests[0]
    if sorted(m["shard"] for m in manifests) != list(range(first["shards"])):
        found.append(f"Shards present: {sorted(m['shard'] for m in manifests)} of {first['shards']}")
    if len({m["all_digest"] for m in manifests}) != 1:
        found.append("The shards collected different tests")
    owners = collections.Counter(node for m in manifests for node in m["selected_ids"])
    found += [f"Selected {count} times: {node}" for node, count in owners.items() if count != 1]
    if hashlib.sha256("\n".join(sorted(owners)).encode()).hexdigest() != first["all_digest"]:
        found.append(f"The shards select {len(owners)} tests, {first['all']} were collected")
    for manifest in manifests:
        selected, results = set(manifest["selected_ids"]), manifest.get("results", {})
        found += [f"Not executed: {node}" for node in sorted(selected - results.keys())]
        found += [f"Executed outside its shard: {node}" for node in sorted(results.keys() - selected)]
        found += [f"Failed: {node}" for node, outcome in sorted(results.items()) if outcome == "failed"]
    return found


def main(root):
    manifests = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(Path(root).rglob("partition.json"))]
    outcomes = {node: outcome for m in manifests for node, outcome in m.get("results", {}).items()}
    for node, outcome in sorted(outcomes.items()):
        if outcome == "skipped":
            print("Skipped:", node)
    found = problems(manifests)
    print("\n".join(found))
    print("COLLECTED", manifests[0]["all"] if manifests else 0, "EXECUTED", len(outcomes),
          dict(collections.Counter(outcomes.values())), "PROBLEMS", len(found))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
