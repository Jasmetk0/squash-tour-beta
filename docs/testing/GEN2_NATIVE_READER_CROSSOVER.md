# Native cold reader crossover: serial vs standard

This opt-in local benchmark measures ordinary Saved Calendar Tour HTTP reads
under the existing reader caps `SQUASH_GEN2_MAX_READERS=1` and `=4`. No
runtime threshold or production verification changed.

From the repository root on Linux, using the locked Python environment:

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_worker_abba > reader-abba.json
```

The runner generates **one** 32-player W52 native career, one eight-player
ranked Cup, **7 matches / 341 rallies**. It takes consistent SQLite backups
at W4 and W28 after explicit Saves; the latter records 24 additional weekly
transitions without another Edition. It losslessly recompresses only verified
closed competition and Edition blobs using the existing L5 compactor,
checkpoints the WAL, and runs an independent anchor-free audit for each
fixture. Each depth then runs its own serial/standard/standard/serial cycle:
four fresh server processes on byte-identical copies of that fixture. Each
does one first Saved GET and one warm repeat. Both responses must equal the
full canonical JSON projection of the Saved fixture (only the known
process-local draft-version reset is applied to the pre-restart reference).
Both SQLite file hashes must still agree after the reads.

## Verified local run · 17 December 2026

Exact measured clean revision
`d5825ae2b5586e8ff38f395434b82f4defa57dac`, tree
`f8036334588daf1d454fda5cf3624c839c2d9d18`; CPython 3.11.18 on the same
locked x86_64 Linux host as the earlier depth probe. Eight arms and 16 HTTP
projections passed; both fixtures independently replayed without an anchor.
The JSON report's SHA-256 was
`30793fcb23181239bd8a9834ca32c1b8ecdf4e106901b943255d680ac1f24070`.

| Fixture | Audited commands / revisions after root | Closed events | Recompressed blobs / selected body bytes before → after | Closed file bytes |
| --- | ---: | ---: | ---: | ---: |
| W4 | 11 / 9 | 5 | 5 of 6 / 654,987 → 449,409 | 1,167,360 |
| W28 | 35 / 33 | 29 | 29 of 30 / 1,612,240 → 674,881 | 2,965,504 |

Body-size savings do not imply smaller physical pages; the file lengths are
the post-compaction and checkpoint fixtures actually cloned.

| Fixture | Input SQLite SHA-256, all four arms | Canonical HTTP JSON SHA-256, all eight GETs |
| --- | --- | --- |
| W4 | `acec0914efd035cf8c78b4b9cf101375f661e5ecd2210e99714dabc594620172` | `868e066e3599eb1f28e6a08169259b82b4dacc49ce69196a78d2dc8713b72f2d` |
| W28 | `dd483e09f9633c2a7590eaff520f9215c664cc8ba07e88041ec18762c8c47855` | `b43a75411d99b8eeb62dd1f1af315972e21ad015a9ba22211da6a91607678b98` |

| Depth / leg / cap | Server ready (s) | First GET (s) | Warm GET (ms) | First GET main / reaped child CPU (s) | Main sampled RSS (KiB) | Completed workers / segments |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W4 A1 / 1 | 2.613 | 0.716 | 13.87 | 0.71 / 0.00 | 207,944 | none |
| W4 B1 / 4 | 2.654 | 0.764 | 13.24 | 0.76 / 0.00 | 212,648 | none |
| W4 B2 / 4 | 2.831 | 0.592 | 14.38 | 0.59 / 0.00 | 208,472 | none |
| W4 A2 / 1 | 2.564 | 0.771 | 12.52 | 0.77 / 0.00 | 209,324 | none |
| W28 A1 / 1 | 2.837 | 0.668 | 15.42 | 0.66 / 0.00 | 211,084 | none |
| W28 B1 / 4 | 2.773 | 2.039 | 16.77 | 0.11 / 6.56 | 151,176 | 4 / 26 |
| W28 B2 / 4 | 2.775 | 1.905 | 12.73 | 0.09 / 6.10 | 150,956 | 4 / 26 |
| W28 A2 / 1 | 2.496 | 0.569 | 12.78 | 0.57 / 0.00 | 207,264 | none |

W4 stayed serial in both caps and the timings overlap. W28 standard invoked
**four actual workers over 26 segments** in both legs and completed exact
materialization (one Edition/row with all 29 closed events). W28 cap 1 median
first read was **0.619 s** (0.569–0.668), vs **1.972 s** (1.905–2.039)
at cap 4. Median W28 main / reaped-child CPU was **0.615 / 0.000 s** at cap 1,
vs **0.100 / 6.330 s** at cap 4. The parent ledger verified 11,633,132
uncompressed bytes at cap 1 vs 133,328 at cap 4; those are not whole-tree
bytes and do not imply cheaper total verification. Warm reads remained
roughly 13–17 ms. These are medians/ranges of two repeats per cap, not
estimated P95s.

CPU uses Linux process and reaped descendants' clock ticks, separately,
excluding server readiness. The main RSS column samples only that process
during the cold request. The sandbox did not enumerate any of the four
actual workers for RSS sampling, so whole-tree and worker memory at W28
cap 4 are **unavailable**, not zero. The measured JSON initially reflected the
main-only sampled total; the post-measurement reporting guard now emits
`null` for incomplete worker/tree memory. That pure reporting guard was checked
on all eight original records and serial/visible-worker controls, without
rerunning the timings. There is no proof of lower total RAM at cap 4.

This shows a real parallel-reader penalty on **one sparse** generated history,
not a reason to change the default for dense careers or reference FAX/ATP.
Validate both sparse and dense exact workloads with actual worker accounting
before considering any threshold policy. The two discarded harness setups
caught an incorrect compactor report key and a process-local draft-version
comparison; no results from either attempt are included.
