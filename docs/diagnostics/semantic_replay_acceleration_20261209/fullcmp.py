import argparse, hashlib, json, pathlib
_ap = argparse.ArgumentParser(description='Per-section table of whole-pass arms.')
_ap.add_argument('dirs', nargs='+', type=pathlib.Path, help='per-arm output directories')
dirs = [d.resolve(strict=True) for d in _ap.parse_args().dirs]
for _d in dirs:
    if not _d.is_dir():
        raise SystemExit(f'not a directory: {_d}')
sec = {}; hist = {}; whole = {}; order = []
for d in dirs:
    p = pathlib.Path(d); arm = p.name
    rows = []
    for f in ('before-restart.jsonl', 'after-restart.jsonl', 'all.jsonl'):
        fp = p / f
        if fp.exists():
            rows += [json.loads(l) for l in fp.read_text().splitlines()]
    for r in rows:
        if r['label'] == 'whole':
            whole[arm] = r
        elif r['label'] == 'history':
            h = dict(r); h.pop('label')
            hist[arm] = hashlib.sha256(json.dumps(h, sort_keys=True).encode()).hexdigest()
        elif 'wall' in r:
            if r['label'] not in order: order.append(r['label'])
            sec.setdefault(r['label'], {})[arm] = r
        elif r['label'] == 'work':
            sec.setdefault('_work', {})[arm] = r
arms = [pathlib.Path(d).name for d in dirs]
print('| section | ' + ' | '.join(arms) + ' |'); print('|---' * (len(arms) + 1) + '|')
for l in order:
    print(f'| {l} | ' + ' | '.join(f"{sec[l][a]['wall']:.1f}" if a in sec[l] else '-' for a in arms) + ' |')
print('| **whole wall** | ' + ' | '.join(f"{whole[a]['wall']:.1f}" if a in whole else '-' for a in arms) + ' |')
print('| whole CPU | ' + ' | '.join(f"{whole[a]['cpu']:.1f}" if a in whole else '-' for a in arms) + ' |')
print('| peak RSS MiB | ' + ' | '.join(f"{whole[a]['rss_kib']/1024:.0f}" if a in whole else '-' for a in arms) + ' |')
print('| commit | ' + ' | '.join(whole[a]['commit'][:8] if a in whole else '-' for a in arms) + ' |')
print('history digest (all physical tables + revisions + audit + nodes):')
for a in arms: print(' ', a, hist.get(a))
print('work:', {a: (r.get('final_head'), r.get('slots'), r.get('matches')) for a, r in sec.get('_work', {}).items()})
print('input sha:', {a: whole[a]['input']['sha256'][:12] for a in whole})
