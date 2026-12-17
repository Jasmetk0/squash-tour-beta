# Native Gen II terminal synthetic season: reader cap 1 vs 2

Paired Linux loopback HTTP diagnostic on the exact retained **synthetic**
1,000-player W52 → S2 W1 checkpoint from
[`5f991c7c`](https://github.com/Jasmetk0/squash-tour-beta/commit/5f991c7cad5888e1e6405f3a27796a448fc69745).
This measures the ordinary native Admin inspection, not the Managed career
registry, full automatic season, reference FAX/ATP, or a release gate. The host,
source code and one disposable SQLite copy were held fixed. Four fresh server
processes ran sequentially in cap order 1/2/2/1 under the locked Python 3.11.18
environment. The process did not clear the host OS file cache. Each leg
starts an authenticated runtime, times a full cold GET, and then compares it
exactly with a full warm GET. No runtime, verification, pool or policy changed.

From the exact source checkpoint `6302f71e507932bd62d771c5f352a082054b7b48`
on base `b0fafea1196510b76b40b52a5d889fa97a74d657`:

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.terminal_worker_abba \
  --checkpoint /path/to/readonly-synthetic-season.sqlite > reader-terminal-abba.json
```

The exact immutable source SHA is
`f2d68bfd240b036f1162cedd655c4e50ab8440d9b7ff96ab4f2348aaf88d727f`.
The harness accepts that exact SHA and clean HEAD/root only, uses one
97,497,088-byte temporary copy and checks that every leg leaves the database
and its Saved identity physically unchanged. It asserts the full HTTP DTO
digest across all eight requests, including 1,000 retained players, 8
closed Editions, 60 real matches and one completed season. Every leg's cold
profile had 83 closed events and 8 verified rows. The canonical response
SHA-256 was
`3cb9d21cc99602ed0b7031d220a9b812a34b3b7b4ad5726b75d7708002c60875`.
Raw measurement report SHA-256:
`b5853cf8c6d1e1b0a4cb49e05b0e7b428c7f0f5cc7f272333b59a6d76eaacc94`.

| Leg (cap) | Server ready (s) | First GET (s) | Warm GET (s) | First GET parent + reaped children CPU (s) | Peak sampled parent RSS (KiB) | Completed workers / partitions |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A1 (1) | 5.388 | 11.050 | 0.344 | 10.99 + 0.00 | 405,544 | none |
| B1 (2) | 4.817 | 8.504 | 0.303 | 0.37 + 11.54 | 306,796 | 2 / 9 |
| B2 (2) | 5.281 | 8.746 | 0.275 | 0.71 + 10.90 | 306,604 | 2 / 9 |
| A2 (1) | 5.083 | 12.462 | 0.290 | 12.13 + 0.00 | 398,832 | none |

Two workers lower the median first GET from **11.756 s to 8.625 s
(−26.6%)** on this exact fixture, with slightly higher total server-process
tree CPU (**11.56 s to 11.76 s**, +1.7%). CPU uses the Linux child-reaping
ticks for these scopes and does not include client decoding or readiness.
The sandbox did not enumerate both live worker processes for RSS accounting;
worker-mode aggregate RSS is **unavailable**, not zero, and the lower parent
RSS does not establish a total-memory reduction. Warm timings overlap.

The [32-player compacted fixture](GEN2_NATIVE_READER_CROSSOVER.md) favored
serial over four workers at W28. This larger fixture shows the opposite
direction at cap two, not a population or event-count cutoff: the compaction,
calendar topology, amount of sporting evidence and tested cap differ.
Two legs per cap do not establish an SLA, justify a change to defaults or
replace matched dense/reference evidence.
