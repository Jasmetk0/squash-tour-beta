"""py-spy raw analyzer. usage:
  prof.py FILE top [N] [filter]           inclusive by function (filter: substring in stack)
  prof.py FILE tree ROOTSUBSTR [depth] [min_s]   children tree under first frame matching ROOTSUBSTR
  prof.py FILE self [N] [filter]          self time by function
"""
import sys
from collections import defaultdict

RATE = 100.0


def load(path):
    out = []
    for line in open(path):
        line = line.rstrip("\n")
        if not line:
            continue
        stack, _, n = line.rpartition(" ")
        frames = stack.split(";")
        out.append((frames, int(n)))
    return out


def short(f):
    name, _, loc = f.partition(" (")
    loc = loc.rstrip(")")
    file = loc.rsplit("/", 1)[-1].split(":")[0]
    return f"{name} [{file}]"


def main():
    path, mode = sys.argv[1], sys.argv[2]
    data = load(path)
    total = sum(n for _, n in data)
    print(f"total {total/RATE:.1f}s")
    if mode in ("top", "self"):
        N = int(sys.argv[3]) if len(sys.argv) > 3 else 40
        flt = sys.argv[4] if len(sys.argv) > 4 else None
        acc = defaultdict(int)
        for frames, n in data:
            if flt and not any(flt in f for f in frames):
                continue
            if mode == "top":
                for f in set(short(x) for x in frames):
                    acc[f] += n
            else:
                acc[short(frames[-1])] += n
        for f, n in sorted(acc.items(), key=lambda kv: -kv[1])[:N]:
            print(f"{n/RATE:8.2f}s  {f}")
    elif mode == "tree":
        root = sys.argv[3]
        depth = int(sys.argv[4]) if len(sys.argv) > 4 else 3
        mins = float(sys.argv[5]) if len(sys.argv) > 5 else 0.5
        tree = {}
        for frames, n in data:
            idx = next((i for i, f in enumerate(frames) if root in f), None)
            if idx is None:
                continue
            node = tree
            for f in frames[idx: idx + depth + 1]:
                s = short(f)
                ent = node.setdefault(s, [0, {}])
                ent[0] += n
                node = ent[1]

        def show(node, ind):
            for k, (n, ch) in sorted(node.items(), key=lambda kv: -kv[1][0]):
                if n / RATE < mins:
                    continue
                print(f"{'  '*ind}{n/RATE:7.2f}s {k}")
                show(ch, ind + 1)
        show(tree, 0)


if sys.argv[2] != "callers":
    main()


def callers(path, leaf, levels=2):
    data = load(path)
    acc = defaultdict(int)
    for frames, n in data:
        if not any(leaf in f for f in frames[-4:]):
            continue
        if not any("NativeFullSimulationDriver.plan" in f or "inspect" in f.lower() for f in frames):
            pass
        own = [short(f) for f in frames if "beta_engine" in f]
        acc[" <- ".join(reversed(own[-levels:]))] += n
    for k, n in sorted(acc.items(), key=lambda kv: -kv[1])[:30]:
        print(f"{n/RATE:8.2f}s  {k}")


if len(sys.argv) > 2 and sys.argv[2] == "callers":
    callers(sys.argv[1], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 2)
