# Phase 10K generated automatic W52 season

This is a local native Tour API proof at exact Phase 10J product source
`bb9e9e8616efdab5903cd00ef8cfca2a3a6dd320`. Proof checkout for the first
128-player run: `32e37687964bd8547726cb48df1e7e3687b7d85f`. It reuses the
published [Phase 10J scale harness](https://github.com/Jasmetk0/squash-tour-beta/tree/dot/phase10j-automatic-entry-scale-20261217).

Four pairs of owned, generated, same-site mixed 4/8 Main editions play in
W9/W23/W37/W52. Main and Qualification decisions overlap, but match slots
within each pair are staggered. Only the exact native pending Entry
command is authorized; the harness supplies no Player roster, priority,
fitness state, or outcome. It executes normal Review, Execute, Save,
qualifier feed, ranking confirmation and explicit season closure using
actual loopback product routes and SQLite. It is not a protected FAX/ATP
run, same-slot collision acceptance, or a full density reference season.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_full_season \
  --players 128 --progress /tmp/generated-auto-full-128-progress.jsonl
```

Early 128-player signed progress: created in 5.991 s (147,456 B), W5 cold
Entry midpoint saved in 15.086 s (10 revisions), W10 first pair in
45.546 s (31 revisions), W24 second pair in 184.794 s (65 revisions).
The runner tracks each round and date; late W52 outcome and S2 W1 ranking
are verified separately. Full-year time includes ordinary empty-week
progression and deliberately repeated cold processes, not conditions for
a single continuous managed-run performance claim.

The third pair was actually drawn, played and confirmed by the signed W38
checkpoint after 441.071 s. It included 99 authenticated revisions,
24 recurring decision slots, six executed draws, 24 actual playing slots
and six confirmations. Root
`93ce0603379eb85b7cb8dca5264de5155bd4024fc9e4c31f21e8cf3edfbba711`.
An independent read-only diagnostic then confirmed zero drafts after the
second native decision slot at S1 W48, saved sequence 115; no assumption
of W52 play or rollover is made from that diagnostic alone.

## Signed arrival at the actual last week

A real native Save reached S1 W52 after 692.394 s, 123 revisions, root
`fb350a69ec039abfe47ded31096076817f5c3a3f0200c2782d1b68cc88ffec76`.
All eight automatically authored draws exist, with 32 signed decisions.
The early six editions already played and confirmed; the final W52 pair
was then played on a separate cold native process, not assumed complete
from arrival. The final pair must be explicitly confirmed, signed, and
publish at S2 W1 before full-year sporting acceptance.

## Played W52, published S2 W1 and exact cold

The last pair played 15 real matches and was confirmed at W52 (728.277 s,
133 revisions, root
`8e6476f372567c1a5f5226bc467467a8b1e0e34830ca78b4fddd91316b871747`).
Its awards were not prematurely counted at W52. A separate process
reopened that exact signed state, executed the ordinary explicit
`season-transition`, and saved S2 W1. Another fresh process matched the
full saved sporting projection and first season closure (756.036 s total,
9.078 s cold startup and full view).

S2 W1 retains all 128 identities, eight signed edition histories, 60 actual
matches (3,388 rallies), 12 genuine Q winners appearing in Main and 68
official award rows. The last W52 pair contributes 17 of those rows and its
exact sporting evidence is unchanged on rollover. The clean SQLite is
20,127,744 B, 134 revisions, zero pending WAL, SHA-256
`1ec169ee68c1ca97e3891fc2d773e59f1279dcc327a427d445356e7efed99844`,
head `gen2-saved-d0749d9aa4dd4cad96a877512f03b283`,
root `869dcd796d8b8e5b9c7dbc6cc23da7d6cfdefa5958f20c26c7fe6e6043abf41d`.
No raw DB is part of the proof branch.

**Independent replay passed:** 133 commands and 133 descendants from the
exact opening revision, without an anchor, reproducing the S2 W1 signed
head in 97.157 s. SQLite physical SHA-256 remained unchanged with zero
pending WAL. Whole wall time 853.203 s; 821.531 s reaped child CPU, largest
reaped individual child RSS 672,752 KiB. Sampled summed RSS peaked at
909,296 KiB (888 MiB, shared pages may be counted twice); peak sampled WAL
4,433,152 B (not device I/O). Minimum available host memory of 2,678,536 KiB
reflects concurrent unrelated workloads, not benchmark memory usage.
These are first-trial operational observations, not a paired performance
regression comparison.

[Exact generated full-year 128 evidence](GEN2_PHASE10K_FULL_AUTOMATIC_SEASON_128.jsonl).
