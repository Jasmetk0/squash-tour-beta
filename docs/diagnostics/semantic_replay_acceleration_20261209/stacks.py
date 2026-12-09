import sys, re, collections
path = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else "top"
rows = []
for line in open(path):
    stack, _, n = line.rstrip().rpartition(" ")
    rows.append((stack.split(";"), int(n)))
total = sum(n for _, n in rows)
def name(f):  # "func (file:line)"
    m = re.match(r"(.*) \((.*?):(\d+)\)", f)
    return (m.group(1) + " " + m.group(2).split("/")[-1]) if m else f
if mode == "top":
    incl = collections.Counter(); selfc = collections.Counter()
    for frames, n in rows:
        seen = set()
        for f in frames:
            k = name(f)
            if k not in seen: incl[k] += n; seen.add(k)
        selfc[name(frames[-1])] += n
    print("total", total)
    print("== inclusive"); [print(f"{v/total*100:6.2f}% {v:6d} {k}") for k, v in incl.most_common(int(sys.argv[3]) if len(sys.argv)>3 else 80)]
    print("== self"); [print(f"{v/total*100:6.2f}% {v:6d} {k}") for k, v in selfc.most_common(50)]
elif mode == "under":
    pat = sys.argv[3]; depth = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    c = collections.Counter(); tot = 0
    for frames, n in rows:
        names = [name(f) for f in frames]
        idx = next((i for i, k in enumerate(names) if pat in k), None)  # plain substring
        if idx is None: continue
        tot += n
        child = " > ".join(names[idx+1: idx+1+depth]) or "<self>"
        c[child] += n
    print("under", pat, tot, f"{tot/total*100:.1f}%")
    for k, v in c.most_common(40): print(f"{v/total*100:6.2f}% {v:6d} {k}")
