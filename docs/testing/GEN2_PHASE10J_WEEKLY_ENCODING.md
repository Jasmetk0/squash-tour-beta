# Gen II: exact live weekly record encoding

The Phase 10I profile pointed to model materialization, not closed-ranking
projection. The existing replay composer encodes sporting record arrays by
value. A live L5 transition still serialized a complete
`CalendarNativeSportingWeek` via `model_dump` plus JSON. Each native event carries
four 57-attribute rosters with repeated values; one instrumented 1,000-player
transition spent 169 ms in that event's nested model dump alone. The code now
uses the existing exact composer for that one event type. It keeps existing
scope limits and serializer compatibility checks/fallback. Global Slot
encoding, externally supplied inputs, native event validators, hashes,
ledger membership, and cold replay authority are unchanged. The separate
opt-in C++ writer is not routed through this change.

## Matched Linux results

Four fresh Python processes in ABBA order, each building a disposable copy
of the exact generated 10I 1,000-player S2W1 checkpoint (16 editions and 130
prior matches). The operation is one ordinary week transition in L5, followed
by normal Save and semantic cold reopen. Only the event encoding function
differs in the reference arm. It uses the same deterministic explicit test
Save ID across copied stores for strict root equality.

| Operation | Baseline wall (s) | Composed wall (s) | Baseline thread CPU (s) | Composed thread CPU (s) |
| --- | ---: | ---: | ---: | ---: |
| Initial open | 3.448 | 3.272 | 3.431 | 3.266 |
| Preview | 0.953 | 0.656 | 0.951 | 0.656 |
| Execute | 1.396 | 1.078 | 1.393 | 1.072 |
| Save | 0.217 | 0.232 | 0.217 | 0.232 |
| Post-save cold open | 2.602 | 2.531 | 2.599 | 2.523 |

Save and cold improvements **not established**. Peak process RSS went from
332,304–332,468 KiB to 339,372–339,900 KiB (+2.2%); both ended at exactly
98,856,960 SQLite bytes. Both Preview and Execute outputs, initial/final
Saved positions, and final root were identical across all four legs. A separate
eight-leg in-process crossover showed the same direction for Preview
(0.748 → 0.410 s CPU) and Execute (1.255 → 0.906 s); its process-wide maximum RSS
cannot be compared by arm. This is scoped Linux proof, not faster matches,
full-season, FAX, ATP, or Windows performance. Raw independent-process
[operations and digests](evidence/gen2-phase10j-weekly-encoding-abba.json).

Reproduce with locked Python dependencies and an independently confirmed
read-only generated source (the tool rejects a different source SHA):

```sh
for arm in A B B A; do
  PYTHONPATH=src:. python -m tools.gen2_controlled_bench.weekly_canonical_ab       /absolute/path/to/generated-1000-16-editions-S2W1.sqlite "$arm" || exit
done
```
