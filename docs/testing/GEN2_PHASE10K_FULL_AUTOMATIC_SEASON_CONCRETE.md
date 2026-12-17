# Final-tree 256-player full automatic season, concrete compatibility

Candidate product: `5557c044356805d5bb09458eee068b54d0812e3c`.
This optional, local-only trial uses the same eight owned generated editions
in four W9/W23/W37/W52 pairs as the smaller v1 control. It enables the
explicit `concrete-same-venue-slots.v1` availability policy consistently for
all eight editions, but does not enable public forecasting. Match slots
remain staggered; exact W52 play and closure are required.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_full_season \
  --concrete-availability --reuse-saved-view --players 256 \
  --progress /tmp/generated-auto-full-256-concrete-progress.jsonl
```

The client reuses the already observed clean Saved view to set the exact
expected head and checkpoint/Tour fingerprints for server CAS. It still
sends the ordinary Preview, verifies the full view is unchanged after
Preview, executes the exact reviewed hash, and checks the clean post-Save
view and parent. It therefore omits only a redundant full GET immediately
before Preview. This reduces harness traffic; overall numbers are
descriptive and not a speedup or a paired population comparison against v1.

The witness requires eight Main cuts against exact owning ranking
publications, eight later exact Final Commitment fields including
Qualification candidates, and twelve unique signed deadline decision
slots. There must not be a false potential collision or unresolved
movement warning for this explicit same-site staggered fixture. The
triggering decisions, Final fields and deadlines are independently tied to
signed append-only history by the anchor-free replay.

## Observed exact final-tree milestones

Proof checkout `61d9bd2b30686a6c7bbd6d49c01925974297d47f`,
tree `20414526dfd274382e915d492b2f01214dfdf6a5`. No product or workflow
file differs from the declared final product. The owned eight-edition
concrete package was admitted in 8.266 s. The W5 signed midpoint reached
21.463 s and was reopened in a new real process. W10 completed the first
two concrete same-site draws, all eight playing slots and both
confirmations at 56.680 s; 31 signed revisions, exact root
`fd813aa9d9896857f2ad44e7d35761907219a33edf516ab97f35e8c7b54f3def`.
Main/Final-cutoff assertions were live during those commands; this
milestone is not a full-season or replay pass.

W24 signed in 158.994 s, 65 authenticated revisions; root
`3047c717812cb1c13c9aff3c35df2a4604bec60ef3a7849a7fc6c0f84a5c9ea8`.
The first four editions drew and completed, with 16 recurring decision
slots, 16 played slots and four confirmations. Concrete Main and Final
field checks continued to pass. Six-to-eight edition archival and actual
S1W52 play remain separate checks.

W38 signed in 328.668 s, 99 revisions, root
`4445471f2177d135e5823fc70a8a5e72083e138f18c164d5e6bf77e56b8fa0e4`.
All six automatic editions to date drew and confirmed across 24 playing
slots and 24 recurring decisions. The following segment cold-reopened
this actual checkpoint for the W52 tail.

## Exact final-tree W52 closure and S2 W1 cold projection

Signed arrival at W52 506.176 s, 123 revisions. The final paired editions
then played and confirmed 15 actual games, with clean combined W52 saved
at 537.273 s (133 revisions) before their points were counted. The ordinary
explicit season transition published those 17 new award rows, retained
the same final pair's signed results, and closed S1. A fresh process
reopened exact S2 W1 at 563.884 s (9.668 s cold read).

The season retained all 256 identities, including five retired players
(none of them held one of these event awards). All eight editions'
60 matches, 3,069 rallies, 12 actual Q winners in Main and 68 published
awards were verified. Historical signed contributions exactly match
separate edition awards. Concrete witness passed all eight exact Main
cutoffs, eight exact Final Commitment fields including 32 real
Qualification candidates, and 12 distinct eligible decision deadlines.
Forecasting was not enabled, and there were no false commitment warnings
for these same-site staggering constraints.

Clean SQLite 31,240,192 B, 134 revisions, zero pending WAL;
head `gen2-saved-58910e9da29849928d2ff104ed03d04d`,
root `c52cd30384d4045ec5fd7ced75424376d305941a666b66af073d51829b5f4349`,
SHA-256 `f5200566ecd45fce44a0ace7c6a50bf0580e58588bf4603e7cfa90181059b78e`.
Whole exact sporting projection SHA-256:
`3f3e75db0c6fa2172d5f12e2ec40de13bba7251ce3850038804c4da743c51b18`.

**Anchor-free exact verification passed:** 133 commands and 133 descendants
from the actual opening revision took 92.314 s; independent replay produced
the same terminal signed head and unchanged physical SQLite SHA-256 with
zero pending WAL. Whole run 656.210 s, 620.575 s reaped child CPU, largest
reaped individual child RSS 831,288 KiB, summed sampled peak RSS
1,084,688 KiB (~1.03 GiB; potentially shared pages counted twice). Peak
sampled WAL 4,647,392 B. These process/tree and SQLite footprint metrics
are not host memory or physical-device I/O.

[Exact generated final-tree 256 evidence](GEN2_PHASE10K_FULL_AUTOMATIC_SEASON_256_CONCRETE.jsonl).
No raw SQLite, private package, hosted workflow or runtime changes are part
of the proof branch.
