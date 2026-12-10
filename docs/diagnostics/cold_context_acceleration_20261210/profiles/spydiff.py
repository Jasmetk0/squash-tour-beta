import sys, re, collections
RATE = 50.0
def load(path):
    inc, self_ = collections.Counter(), collections.Counter()
    total = 0
    for line in open(path):
        line = line.rstrip()
        if not line: continue
        stack, n = line.rsplit(" ", 1); n = int(n)
        frames = [re.sub(r":\d+\)$", ")", f) for f in stack.split(";")]
        frames = [re.sub(r"\(/.*?/(src|scratchpad|lib)/", r"(\1/", f) for f in frames]
        total += n
        for f in set(frames): inc[f] += n
        self_[frames[-1]] += n
    return total, inc, self_
tb, ib, sb = load(sys.argv[1]); tf, if_, sf = load(sys.argv[2])
print(f"total B {tb/RATE:.1f}s F {tf/RATE:.1f}s")
for name, a, b in (("INCLUSIVE", ib, if_), ("SELF", sb, sf)):
    print("==", name, "largest |F-B|")
    keys = set(a) | set(b)
    for k in sorted(keys, key=lambda k: -abs(b[k]-a[k]))[:int(sys.argv[3]) if len(sys.argv)>3 else 40]:
        print(f"{a[k]/RATE:8.1f} {b[k]/RATE:8.1f} {(b[k]-a[k])/RATE:+8.1f}  {k[:150]}")
