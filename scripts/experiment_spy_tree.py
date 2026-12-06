"""[EXPERIMENT · DO NOT MERGE · PR #1991] Inclusive call tree from py-spy raw (collapsed) output.

Usage: python scripts/experiment_spy_tree.py SPY_RAW.txt ROOT_SUBSTRING MAX_DEPTH MIN_SECONDS (50 Hz samples).
"""
import sys, re, collections
path, root, maxd, thr = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
def short(f):
    m = re.match(r"(.*) \((.*):(\d+)\)", f)
    if not m: return f
    fn, file, line = m.groups()
    file = file.split("beta_engine/")[-1] if "beta_engine" in file else file.split("/")[-1]
    return f"{fn} [{file}:{line}]" if "beta_engine" in m.group(2) else f"{fn} [{file}]"
tree = {}
def add(node, frames, n):
    node.setdefault("_n", 0); node["_n"] += n
    if frames:
        add(node.setdefault(frames[0], {}), frames[1:], n)
top = {}
for line in open(path):
    stack, _, n = line.rstrip().rpartition(" ")
    frames = stack.split(";")
    idx = next((i for i, f in enumerate(frames) if root in f), None)
    if idx is None: continue
    # strip line numbers for merging except keep function+file
    fr = [re.sub(r":\d+\)$", ")", f) for f in frames[idx:]]
    add(top, [short(f.replace(")", ":0)")) if False else short(f) for f in fr], int(n))
def show(node, d):
    if d > maxd: return
    kids = sorted(((k, v) for k, v in node.items() if k != "_n"), key=lambda kv: -kv[1]["_n"])
    for k, v in kids:
        if v["_n"] / 50 < thr: continue
        print("  " * d + f"{v['_n']/50:7.1f} {k}")
        show(v, d + 1)
show(top, 0)
