# Phase 10J automatic Entry scale evidence

The baseline runs the admitted, generated W52 native category through the
unmodified Gen II HTTP application at `366a0a0270ef800d004f6e5b80247ec7428e858e`
with harness `c21749c`. This is one actual edition, not a simultaneous
portfolio test. No input rosters were supplied. A wrong stage and an explicit
extra client roster were rejected; a valid announcement Execute retry
returned the same receipt. Native Main and Qualification bind the same
saved ranking publication, even across a process restart.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_scale \
  --players 256 --progress /tmp/generated-auto-256-progress.jsonl
```

| Observed | Result |
| --- | ---: |
| Generated players | 256 |
| Signed Main / Q application counts | 96 / 77 |
| Actual matches / rallies | 9 / 431 |
| Q winners appearing in opening Main / published ranking awards | 2 / 10 |
| Fresh process open plus first exact signed W8 view | 4.789 s |
| Anchor-free verification republished the original head | 16 steps / 16 descendant revisions (10.663 s) |
| Complete wall time | 48.645 s |
| Reaped child CPU / largest individual reaped child RSS | 43.126 s / 275,844 KiB |
| SQLite after cold close | 4,026,368 B / 17 revisions / 0 pending WAL bytes |

The replay preserved the captured physical SQLite SHA-256
`3736e1000b15c25919adcf7bd080060d459e2d832693601b803a0b57051c59ed`
and signed terminal root
`db5e3d7d743ace4dcc543792162814f69d78cd57ed0320a9774c2069bd529989`.
Metrics are one isolated run; RSS is not a sampled summed process-tree peak.
The checkpoint is generated only and is not included in Git.

[Exact generated evidence](GEN2_PHASE10J_AUTO_ENTRY_256_BASELINE.jsonl).

## Separate simultaneous portfolio gates

The staged portfolio fixture intentionally uses different workload shape:
256 with two same-week editions, 512 with four across two play weeks, and
1,000 with six across three play weeks. A runtime result needs both
automatic fields for each shared calendar week without caller rosters,
standalone proof of simultaneous slot disjointness and unique matches, actual
Q entrants fed through to Main, signed displayed ranking equality, a fresh
server cold reopen, and exact independent anchor-free replay. Merely
generating the fixture or validating synthetic witness rows does not show
portfolio runtime compatibility. The larger A/B population levels should
not run before deterministic multi-edition 256 evidence is secured and the
coordinator authorizes the next resource lane.

## Runnable portfolio lane (requires the separately owned runtime)

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_scale \
  --portfolio --players 256 --progress /tmp/generated-portfolio-256-progress.jsonl
```

This lane admits mixed 4/8 Main geometries using the real portfolio
schema. Both editions of each pair play in the same week (W9, W14 and W19
as population stages are extended), with overlapping Main/Qualification
decision weeks but **staggered** playing slots. The current lane's proof
detects double-booking if a slot is actually shared; it does not claim
overlapping playing-slot commitments describe a supported product policy.
Restart happens during Entry, after each published window, and before the
final signed projection and independently reproduced replay. Observed
Linux process-tree RSS can count shared pages twice; sampled WAL peaks
may miss transients and are not disk I/O. No artificial memory limit,
deadline changes, network or player roster overrides.

## 256-player preliminary portfolio result

The first mixed-geometry actual portfolio run used runtime
`7488fead20365b72284de208d8f8c6ea01617ad6` and proof harness
`407a5282def54a5c8ec76ee6e95c4a1d7e021c9a`, before additional
draw-ownership and movement proof guards. It executed eight recurring
global automatic decision slots, two draws, eight Sim Slots and both result
confirmations with no manually selected fields. Native Save made the W5
restart safe. Both W9 editions completed, with 15 actual games, 832 rallies,
three Q winners actually taking Main places and 17 signed ranking awards.
The unchanged signed W10 head and SQLite SHA were verified again by a cold
server and independent anchor-free audit (30 commands/30 descendants,
17.443 s audit). Whole trial 91.234 s, child CPU 81.809 s, max individual
reaped child 357,468 KiB, peak sampled WAL 4,313,672 B.

The preliminary process observer saw only the harness PID in this sandbox:
**aggregate RSS was not measured**. The resource observer was corrected and
independently checked before the next stage. This evidence is not final-head
acceptance, does not cover simultaneous play slots, and cannot be compared
as a paired runtime speed result against the one-edition baseline.

[Exact generated preliminary portfolio evidence](GEN2_PHASE10J_AUTO_ENTRY_256_PORTFOLIO.jsonl).

## 512 players on the strict draw-ownership candidate

Exact product source `7efd82a5fdc235be8c82e5e1c8ba320d34858ac5` and
proof checkout `6734188b345241b999f20b548581b93110edffb4`. Two pairs,
synthetically declared at the same reviewed site, played in W9 and W14.
The early and later pairs used mixed 4/8 main geometry, staggered match
slots within each week, and overlapping Entry decision windows. The
first pair's play overlapped the next pair's Entry decisions. No client
rosters or movement evidence from outside the fixture entered the API.

Clean signed checkpoints: W5 34.204 s, W10 106.886 s, W15 201.875 s.
At W15 the fresh native server matched the exact prior sporting and file
checkpoint (cumulative 210.865 s). Completed: 16 recurring decision slots,
four automatic draws, 16 actual simulation slots and four result
confirmations: 30 actual matches, 1,563 rallies, six true qualifying
winners who appeared in Main, 34 exact ranking award rows. Every player
in every signed draw had a confirmed application traceable to its
original valid sporting decision and the same Main-close publication.

Clean terminal SQLite 17,448,960 B, 56 saved revisions, zero pending WAL;
head `gen2-saved-0fc1c27e64cb4207b19cb8a15157facf`, signed root
`1cb34edf6c9a589ccc2d51bfa7e68c4a050d296ebd2dd8a1532b883b05e7c315`,
SQLite SHA-256 `2501ab1e92ea0c7dd75c86f0792a1532c2e2679c0f1e13a3e237a774b516181d`.
No raw snapshot is included.

**Independent replay passed:** 55 commands and 55 descendant revisions from
the opening revision, without an anchor, exact W15 head and unchanged
physical SQLite SHA-256. Replay took 51.832 s; whole trial took 262.703 s
with 235.575 s child CPU. The observed summed process-tree peak was
720,048 KiB (703 MiB; two simultaneous processes; shared pages can count
twice), with maximum individual reaped child RSS 479,960 KiB. Peak sampled
WAL was 4,486,712 B. Other workloads shared this host; its minimum observed
available memory (2,266,916 KiB) is not attributed to this run. Sampled
store sizes are not device I/O; no physical disk claim.

[Exact generated strict 512 evidence](GEN2_PHASE10J_AUTO_ENTRY_512_PORTFOLIO.jsonl).
This is synthetic, staggered match-slot acceptance only. Protected FAX/ATP,
default policy changes, a dense full season, and real same-slot collision
resolution were not tested by this workload.
