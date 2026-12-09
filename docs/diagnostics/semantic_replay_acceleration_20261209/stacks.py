import argparse, collections, pathlib
_ap = argparse.ArgumentParser(description='Summarise py-spy collapsed stacks.')
_ap.add_argument('path', type=pathlib.Path); _ap.add_argument('mode', nargs='?', default='top'); _ap.add_argument('rest', nargs='*')
_args = _ap.parse_args()
path = _args.path.resolve(strict=True); mode = _args.mode; rest = _args.rest
if not path.is_file():
    raise SystemExit(f'not a file: {path}')
rows = []
for line in path.read_text().splitlines():
    stack, _, n = line.rstrip().rpartition(" ")
    rows.append((stack.split(";"), int(n)))
total = sum(n for _, n in rows)
def name(f):  # "func (file:line)"
    func, sep, loc = f.rpartition(" (")
    if not sep or not loc.endswith(")"):
        return f
    file = loc[:-1].rpartition(":")[0]
    return func + " " + file.split("/")[-1] if file else f
if mode == "top":
    incl = collections.Counter(); selfc = collections.Counter()
    for frames, n in rows:
        seen = set()
        for f in frames:
            k = name(f)
            if k not in seen: incl[k] += n; seen.add(k)
        selfc[name(frames[-1])] += n
    print("total", total)
    print("== inclusive"); [print(f"{v/total*100:6.2f}% {v:6d} {k}") for k, v in incl.most_common(int(rest[0]) if rest else 80)]
    print("== self"); [print(f"{v/total*100:6.2f}% {v:6d} {k}") for k, v in selfc.most_common(50)]
elif mode == "under":
    pat = rest[0]; depth = int(rest[1]) if len(rest) > 1 else 1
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
