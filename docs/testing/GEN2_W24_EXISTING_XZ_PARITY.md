# Dense synthetic W24: verified cp.events-only cold compaction

One sequential local test on an owned disposable copy of the exact dense
16-Edition W24 checkpoint. Uses the shipped `L5Store.compact_cold`
(XZ preset 3) and its ordinary authenticated decoder. The original source
was SHA-pinned before/after, never opened for writing, never relabelled,
and retained. Scope is the same 86 authenticated terminal closed
`cp.events` elements from the prior streaming comparison; no `tour.receipts`
rewrite, VACUUM, changed defaults, hosted execution, proprietary FAX, or
1,000-player extrapolation.

- All 86 modified bodies decode to the exact original bytes and retain
  their content digests; 897 other compressed bodies are bit-identical.
  Saved HEAD/root, the entire revision table, index, branch and meta rows
  stayed unchanged.
- Complete ordinary loopback HTTP Calendar Tour view, canonicalized as
  JSON, was identical in fresh processes before/after
  (`6883cc522f8f960e8447ea1e3353f9a968e6c1a78c88fc32ad0203ba91b90283`).
  Ranking digest and exact sporting JSON also matched: 16 Editions, 120
  matches, 6,194 rallies and 136 point award rows at the original S1 W24.
- The compacted copy independently replayed 156 revisions/commands from
  genesis without an anchor, reaching the same exact Saved head as the
  earlier untouched control. No duplicate baseline replay was run.
- Compaction took 5.560 s wall / 5.554 s process CPU. Independent compacted
  replay took 104.006 s wall. Fresh-process-to-HTTP-view samples were 19.180 s
  before and 13.236 s after. The order was fixed and another endurance
  workload was active: these do not establish a cold latency improvement
  or regression, and do not flush OS page caches.

| Physical measure | Untouched copy | Compacted copy |
| --- | ---: | ---: |
| `cp.events` bodies | 15,621,398 B | 9,823,484 B |
| All stored compressed blobs | 20,251,775 B | 14,453,861 B |
| Actual SQLite file | 21,762,048 B | **21,938,176 B** |
| Freelist pages (4,096 B/page) | 0 | 1,435 (5,877,760 B) |
| Allocated nonfree page bytes | 21,762,048 B | 16,060,416 B |
| WAL bytes at snapshot | 0 | 0 |

SQLite grew 176,128 B despite saving 5,797,914 B of blob bodies. The
released pages are available for SQLite reuse; no external file or backup
size benefit is demonstrated. Do not select automatic live compaction
based on these figures. An explicitly reviewed snapshot export/reclaim
boundary could be assessed separately if external storage is the goal.

The script requires at least 4 GiB available memory and 1 GiB temporary
space before copying, and stalls before additional legs below 3.4 GiB /
850 MiB. All four entry gates passed; another workload drove observed
available memory below the new-leg threshold during the already-running
independent replay, and no new leg was started. The owned temporary
workspace was removed at successful exit.

```bash
PY=/path/to/locked-linux-venv/bin/python
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. "$PY" \
  -m tools.gen2_controlled_bench.terminal_closed_xz_parity \
  --source /path/to/authorized-generated-dense-W24.sqlite
```

See the [actual JSONL verdict](GEN2_W24_EXISTING_XZ_PARITY.jsonl).
