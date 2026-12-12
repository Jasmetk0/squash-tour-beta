"""EXPERIMENT — DO NOT MERGE. Gen II-L2 phase 5 log comparisons.

  same-work REFLOG REPLAYLOG   reference ref-build log vs l2-replay log (aligned revisions)
  engines   LOG_A LOG_B         two ref-build logs of the same plan (per-week wall, content_hash)
"""
import collections
import json
import sys


def same_work(ref_path, rep_path):
    ref=[json.loads(l) for l in open(ref_path)]
    rep=[json.loads(l) for l in open(rep_path)]
    rep={r["sequence"]: r for r in rep if r.get("op")=="revision"}
    # reference: group ops into revisions by save order; seq = 9 + k
    groups=[]; cur=collections.defaultdict(float); acts=[]
    ready_wall = next((r["wall"] for r in ref if r.get("op")=="ready"), None)
    for r in ref:
        if r.get("op") in ("inspect","execute","save"):
            cur[r["op"]]+=r["wall"]; acts.append(r.get("action"))
            if r["op"]=="save":
                acts = ["submit", "approve", "draw"] if set(acts) == {"entry"} else acts
                groups.append((dict(cur), acts, r.get("VmRSS",0)//1024)); cur=collections.defaultdict(float); acts=[]
    lo, hi = min(rep), max(rep)
    def score(off):
        return sum(1 for k,(g,a,_) in enumerate(groups, start=1) if off+k in rep and set(rep[off+k]["actions"])==set(a))
    offset = max(range(0, 30), key=score)
    print("offset", offset, "matched", score(offset), "of", len(groups))
    tot_ref=collections.defaultdict(float); tot_l2=collections.defaultdict(float); n=collections.Counter()
    for k,(g,a,rss) in enumerate(groups, start=1):
        seq=offset+k
        if seq not in rep: continue
        r=rep[seq]
        if set(r["actions"]) != set(a):
            print("MISMATCH", seq, r["actions"], a); continue
        key="+".join(sorted(set(a)))
        tot_ref[key]+=sum(g.values()); tot_l2[key]+=r["execute"]+r["save"]; n[key]+=1
        tot_ref["ALL"]+=sum(g.values()); tot_l2["ALL"]+=r["execute"]+r["save"]; n["ALL"]+=1
        last=(seq, rss, r.get("VmRSS",0)//1024)
    print(f"seq {lo}..{hi}; reference ready() {ready_wall}s")
    print(f"{'revision kind':38} {'n':>3} {'reference s':>12} {'L2 s':>8} {'ratio':>7}")
    for k in sorted(tot_ref, key=lambda k: (k=="ALL", k)):
        print(f"{k:38} {n[k]:3d} {tot_ref[k]:12.1f} {tot_l2[k]:8.2f} {tot_ref[k]/max(tot_l2[k],1e-9):7.1f}")
    print("last seq, reference RSS MB, L2 RSS MB:", last)


def engines(path_a, path_b):
    def load(p):
        rows=[json.loads(l) for l in open(p)]
        wk=collections.OrderedDict(); hashes=[]; cur=None
        for r in rows:
            if r.get("op")=="ready": print(p.split("/")[-1], "ready", r.get("wall"))
            if r.get("content_hash") and r.get("op")!="save": hashes.append((r.get("action"), r["content_hash"]))
            if "wall" in r and r.get("op") in ("inspect","execute","save"):
                w=r.get("week"); 
                if w: cur=tuple(w) if isinstance(w,list) else (w["season_index"],w["week"])
                wk.setdefault(cur, 0.0); wk[cur]+=r["wall"]
        return wk, hashes, rows
    a, ha, ra = load(path_a); b, hb, rb = load(path_b)
    print("week  base_s  buuk_s  ratio")
    for k in a:
        if k in b: print(k, f"{a[k]:7.1f} {b[k]:7.1f} {a[k]/max(b[k],1e-9):6.2f}")
    n=min(len(ha),len(hb)); eq=sum(1 for i in range(n) if ha[i][1]==hb[i][1])
    print("content_hash equal", eq, "of", n)
    for i in range(n):
        if ha[i][1]!=hb[i][1]: print("first diff", i, ha[i][0], hb[i][0]); break


if __name__ == "__main__":
    {"same-work": same_work, "engines": engines}[sys.argv[1]](sys.argv[2], sys.argv[3])
