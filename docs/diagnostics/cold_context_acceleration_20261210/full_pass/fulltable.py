import json, sys, statistics
root = sys.argv[1]
runs = {"B1": "pair1-buuk", "F1": "pair1-branch", "F2": "pair2-branch", "B2": "pair2-buuk"}
def load(d):
    out = {}
    for l in open(f"{root}/{d}.jsonl"):
        r = json.loads(l); out[r["label"]] = r
    return out
R = {k: load(v) for k, v in runs.items()}
labels = [k for k in R["B1"] if "wall" in R["B1"][k]]
print("| section | buuk 1 | buuk 2 | branch 1 | branch 2 | mean Δ |")
print("|---|---:|---:|---:|---:|---:|")
tot = {k: 0.0 for k in R}
for lab in labels:
    w = {k: R[k][lab]["wall"] for k in R}
    d = statistics.mean([w["F1"], w["F2"]]) - statistics.mean([w["B1"], w["B2"]])
    print(f"| {lab} | {w['B1']:.1f} | {w['B2']:.1f} | {w['F1']:.1f} | {w['F2']:.1f} | {d:+.1f} |")
for group, sel in (("six Saves", lambda l: l.endswith("-save")), ):
    s = {k: sum(R[k][l]["wall"] for l in labels if sel(l)) for k in R}
    print(f"| **{group}** | {s['B1']:.1f} | {s['B2']:.1f} | {s['F1']:.1f} | {s['F2']:.1f} | {statistics.mean([s['F1'],s['F2']])-statistics.mean([s['B1'],s['B2']]):+.1f} |")
print()
for k in R:
    w = R[k]["whole"]; h = R[k]["history"]
    print(k, f"whole {w['wall']:.1f} cpu {w['cpu']:.1f} rss {w['rss_kib']/1024:.0f} MiB commit {w['commit'][:7]} history {h['history_sha256'][:16]} head {h['saved_head_revision_id']} audit {h['audit_sha256'][:12]} nodes {h['nodes_sha256'][:12]}")
hs = {json.dumps(R[k]["history"], sort_keys=True) for k in R}
print("history records identical across all runs:", len(hs) == 1)
