# Final-tree concrete automatic W52 scale: 512 generated players

Exact product source `5557c044356805d5bb09458eee068b54d0812e3c`, clean
exercised proof checkout `61d9bd2b30686a6c7bbd6d49c01925974297d47f`.
Same product, harness, 8 owned generated editions (W9/W23/W37/W52), seed
and concrete policy as the 256 trial; only population changes. Both were
single observations on a shared host, not a statistically controlled
performance study. Forecast off, no manual entrants, no private FAX/ATP,
separate local raw SQLite only. Staggered same-site playing slots are part
of the explicit source, not a collision-resolution claim.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_full_season \
  --concrete-availability --reuse-saved-view --players 512 \
  --progress /tmp/generated-auto-full-512-concrete-progress.jsonl
```

Early clean signed milestones: package admitted 8.278 s, W5 24.688 s
(10 revisions), W10 65.027 s (31 revisions and first two real results).
W24 194.793 s with four actual draws/results, 16 recurring decision slots
and 16 real simulation slots. All concrete Main and Final qualification
field assertions for the first four editions passed. W24 root
`66de76c1f10d97797a366d7d937a268328d494ae8d5dbdf214e79d2be7ac662f`
and 65 authenticated revisions. Full-season and anchor-free verification
require the separate late evidence below.

W38 arrived clean at 395.011 s, 99 revisions, signed root
`598a16a0cbb1d7396c46d309bab6bcd4be5fbfe7de52ff45efb2ebb8bb0875ef`.
Six real draws and confirmations, 24 actual simulation slots and 24
recurring decision slots. A new process then began the final W52 tail.

## Unplanned process interruption and normal draft recovery

The original process reached S1 W52 **arrival** clean at 608.669 s (123
revisions), later saved W52 slot 6 at revision 129, and the environment
detached with exactly one authentic slot-7 Working Draft journal entry.
The source SQLite file and its WAL/SHM were preserved byte-for-byte.
No terminal observer record exists from the interrupted segment; its
reported early wall times are not combined with recovery as a continuous
timing measurement.

A disposable WAL-aware backup of a byte copy was used. Exact verified
clean predecessor head `gen2-saved-e3d74189f73646a6a202820a1ab989f6`,
root `b5ba45b36a9e85fe1fc0517beefbb49de1499a6dd77dcf857ad6e1bad3502dc8`.
The single persisted request was `portfolio-play-w52-slot-7`, with its
exact signed expected predecessor/checkpoint/Tour and original Preview
fingerprint. The runtime's normal authenticated Working Draft recovery
reported one recovered entry independently; the usual Admin API
reopened it, returned the same receipt on idempotent retry, and saved it
once. Slot 8 and both pending result confirmations followed normally.
No manual draft deletion, direct database mutation or replay-from-start
was used to continue.

## Exact S2 W1 sporting result after recovery

W52's final 15 matches were played and confirmed before an explicit
Season Transition. Separate recovery elapsed to signed W52: 41.054 s;
to exact cold S2 W1: 76.653 s (cold start/view 12.808 s). S2 W1 retains all
512 identities (including five retired), eight actual editions, 60 games,
2,959 rallies, 12 genuine qualifiers in Main, and 68 published ranking
awards, including 17 from W52. Prior signed concrete receipt evidence:
eight Main cuts, eight Final fields with 32 genuine Q field candidates,
12 exact deadline slots, no incorrect same-site warning, forecast off.

Disposable terminal SQLite 53,678,080 B, 134 signed revisions, zero
drafts, head `gen2-saved-adcb4efae2f34317930caa0d5fe8d29a`,
root `69fa37a7d6c990af476b2bb5b4016310d289daa5fe996d855ba4961ab5203375`,
SHA-256 `593c3e8cd6b623cef8b739614a44608f667309e9f9c44b32de4361f139bc1dfb`.
Separate outcome projection:
`7da0f21a87ffd9aeaed1f78eafb618c45f7709b8dbd896488f75fc149f7134d5`.

Independent replay passed: 133 commands and 133 signed descendants from
genesis, no acceleration anchor, same terminal head and SQLite digest.
Replay took 122.494 s. Measured recovery segment including audit: 199.231 s,
193.366 child CPU seconds, sampled aggregate peak RSS 1,392,160 KiB
(762 samples, at most seven processes), SQLite 53,678,080 B and sampled
WAL peak 922,912 B. The original database, WAL and SHM digests remained
unchanged. The interrupted original observer recorded 608.669 s at W52
arrival and did not finish; its complete resource totals are unavailable.
Recovery timing is separate, not an uninterrupted full-run benchmark.
The companion JSONL separates both segments.
