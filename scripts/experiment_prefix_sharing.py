"""[EXPERIMENT · DO NOT MERGE · PR #1991] Common prefix/suffix of consecutive Saved v2 revision texts.

Usage: PYTHONPATH=src python -I scripts/experiment_prefix_sharing.py INPUT.sqlite (read-only).
"""
import json, sqlite3, sys, time, hashlib
from beta_engine.infrastructure.db import saved_v2_store as v2
db = sys.argv[1]
c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
fetch = v2.connection_fetch(c)
rows = c.execute("select revision_id, parent_revision_id, payload_json from branch_saved_revisions").fetchall()
env = {r: json.loads(p)["saved_v2"] for r, _, p in rows}
parent = {r: p for r, p, _ in rows}
children = {p: r for r, p, _ in rows if p}
head = next(r for r, _, _ in rows if not parent.get(r))  # oldest
order = [head]
while order[-1] in children: order.append(children[order[-1]])
prev = None; tot = pre = suf = 0; t0 = time.time()
for r in order:
    e = env[r]
    text = v2.materialize(fetch, run_id=e["run_id"], root=e["root"], expected_chars=e["chars"])
    if prev is not None:
        n = min(len(prev), len(text)); lo = 0
        # binary search the longest common prefix with slice compares (memcmp)
        hi = n
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if prev[:mid] == text[:mid]: lo = mid
            else: hi = mid - 1
        # common suffix
        m = n - lo; slo, shi = 0, m
        while slo < shi:
            mid = (slo + shi + 1) // 2
            if prev[len(prev)-mid:] == text[len(text)-mid:]: slo = mid
            else: shi = mid - 1
        tot += len(text); pre += lo; suf += slo
        print(f"{len(text)/1e6:8.2f}M prefix {lo/len(text):6.3f} suffix {slo/len(text):6.3f}")
    prev = text
print(f"total {tot/1e6:.0f}M common-prefix {pre/tot:.3f} common-suffix {suf/tot:.3f} new {(tot-pre-suf)/1e6:.1f}M  {time.time()-t0:.0f}s")
