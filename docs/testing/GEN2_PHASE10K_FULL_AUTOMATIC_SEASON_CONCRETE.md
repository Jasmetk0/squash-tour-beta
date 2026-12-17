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
