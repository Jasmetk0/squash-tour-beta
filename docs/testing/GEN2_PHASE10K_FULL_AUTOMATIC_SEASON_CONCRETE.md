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
