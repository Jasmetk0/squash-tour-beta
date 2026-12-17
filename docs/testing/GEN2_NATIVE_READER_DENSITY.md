# Phase 10D: reader cap on two actual W52 Saved histories

This is generated internal evidence, not FAX, ATP, a license clearance, or an
acceptance benchmark for a large playable season. Both fixtures are at S2 W6
on W52, with 32 generated players and the same scenario seed. The sparse case
plays one eight-player Main (seven matches). The denser case plays four real
4Q/4M/1Q-spot Editions over two seasons on the supported recurring paired
source (24 matches). They match calendar depth/population, not Run identity,
field selections, match data or Saved command count: interpret the density
contrast as two examples, not an isolated cause or calibrated threshold.
There is no new runtime policy or production default change.

## Reproduce

With this worktree's pinned Python 3.11 dependencies, from the checkout:

```bash
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_reader_density > /tmp/reader-density.json
PYTHONPATH=src:. python -m pytest -q tests/tools/test_native_read_accounting.py
```

The probe only accepts generated data in disposable private temporary
directories, not a path to a playable or private career. It drives actual
Admin commands and Save over loopback HTTP, makes SQLite backups, compacts
only eligible existing bodies with canonical-root parity, and independently
replays from the root (no anchors). It reads each identical Saved fixture
copy in a new server process for ABBA (caps 1,4,4,1), and repeats a warm GET
in the same process. All eight arms/16 GETs returned exact complete cold and
warm JSON parity within each fixture including edition/match/ranking
evidence. The source and copied SQLite bytes remained unchanged by the
measured HTTP reads. Both cases used the real native ranking and sporting
engine. See the [complete original measurement report](evidence/gen2-native-reader-density-20261217.json)
(SHA-256 `e8d0477d874104afe8fc4c88a99718443e893d217673461176c3da2d434dc67f`),
measured at exact commit `8062e903f74c3f8671141fa030b3ee8847c12b7e`
(tree `857d2ad28778e2483173b6bc94294a2497857a0c`). The final tooling only
routes untimed fixture server logs away from report stdout and adds reporting
unit tests; the recorded initial JSON was extracted from those untimed logs
without changing the original emitted JSON.

| Generated case | Matches / rallies | Closed Editions / native event entries | Independent replay commands / non-root Saved revisions | Compacted body bytes before → after | Measured SQLite file |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sparse, S2 W6 | 7 / 371 | 1 / 59 | 65 / 63 | 2,851,205 → 989,934 | 5,554,176 bytes |
| Denser, S2 W6 | 24 / 1,275 | 4 / 64 | 73 / 67 | 4,338,903 → 2,092,357 | 7,426,048 bytes |

Body compression is not reduction of physical SQLite file bytes. Both cases
retained no nonempty WAL after the independent verification. Each history's
binary copy digest, complete projection digest and separate played-match and
ranking-row hashes are in the raw report.

## Matched-cap observations

The benchmark uses a Linux x86-64 cloud host, Python 3.11.18, SQLite
backed by a local tmpfs. Startup and first/warm HTTP latencies are distinct.
Actual workers below the cap are intentional: keep the runtime's CPU/RAM
admission checks. The host admitted **3 and 3** workers on sparse and **3 and
2** on denser (56 verified segments in each parallel arm), not four.
Medians summarize two repeats per cap, not distribution percentiles.

| Case / arm | Ready (s) | Cold GET (s) | Warm GET (ms) | Cold main + waited child CPU (s) | Sampled peak RSS main / concurrent group (MiB) | Actual workers | Read / write syscalls |
| --- | ---: | ---: | ---: | --- | --- | ---: | --- |
| Sparse / 1 A1 | 2.558 | 0.935 | 11.9 | 0.93 + 0.00 | 213.8 / 213.8 | 0 | 384 / 5 |
| Sparse / 4 B1 | 2.143 | 2.192 | 10.1 | 0.07 + 4.80 | 147.8 / 448.6 | 3 | 3,767 / 210 |
| Sparse / 4 B2 | 2.250 | 1.758 | 12.0 | 0.07 + 3.84 | 148.6 / 451.7 | 3 | 3,767 / 210 |
| Sparse / 1 A2 | 2.418 | 0.940 | 15.1 | 0.93 + 0.00 | 211.3 / 211.3 | 0 | 384 / 5 |
| Denser / 1 A1 | 3.308 | 3.335 | 18.0 | 3.32 + 0.00 | 240.6 / 240.6 | 0 | 657 / 5 |
| Denser / 4 B1 | 2.304 | 2.780 | 22.3 | 0.07 + 5.93 | 148.7 / 532.3 | 3 | 4,128 / 210 |
| Denser / 4 B2 | 2.409 | 2.592 | 47.0 | 0.08 + 4.35 | 148.7 / 466.4 | 2 | 3,249 / 206 |
| Denser / 1 A2 | 2.405 | 2.736 | 22.1 | 2.74 + 0.00 | 240.3 / 240.3 | 0 | 657 / 5 |

Sparse cold medians **0.937 s (1) vs 1.975 s (cap 4)**. Denser cold
medians **3.036 s (1) vs 2.686 s (cap 4)**; ranges overlap (2.736–3.335
vs 2.592–2.780 s) and the two parallel legs had different actual worker
counts. Serial consumed less CPU and less whole-group RSS on both fixtures.
Main-only RSS would misleadingly favor parallel in both cases. Concurrent
group RSS is sampled every 20 ms, includes auxiliary processes and can double
count shared pages. A memory observation is discarded if production reported
more workers than the group sampling could cover, discounting the one spawn
resource tracker. The measured observations covered all workers.

Linux `/proc/PID/io` deltas are for the server and its waited-for children.
They include Python/package I/O, SQLite, socket and pipe activity, and the
profiling log; they are not SQLite-only disk operation counts. Parent
accumulation of reaped-child counters was checked independently by having
an isolated child read/write known byte counts. The raw report separates
syscalls, logical bytes and kernel storage charges. Charged read bytes were
0–86,016; charged write bytes were zero throughout. On fresh process opens of
local tmpfs copies with normal OS caches, this is **not** a physical disk
throughput benchmark. Independent L5 counter deltas are parent-only,
not totals across children.

**Decision:** preserve the existing admission limit and verification. The
directional denser speedup is a useful candidate for a larger controlled
trial, not enough to adopt an adaptive default. First remeasure a genuinely
dense native whole season once the configuration authority supports it, on
fixed *actual* worker counts, on the intended filesystem and memory budget,
with exact same Saved and projection evidence. Keep serial fallback and
complete verification unchanged.
