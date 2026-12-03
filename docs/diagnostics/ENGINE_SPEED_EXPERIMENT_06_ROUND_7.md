# Experiment 06 / round 7 — index disciplinary zero eligibility once

**DO NOT MERGE.** Independent runtime hypothesis, baseline `be945627247998984b065050d9f473dd9bd172cd`, parent `d87195be99b23e4d00db1f19f97b6b001bec2deb`. The actual branch already contains round 2 changes in the same file, but the measured B is the common baseline with ONLY the zero-index block replaced, not the combined branch. The block was byte-identical on both refs before this round.

## Hypothesis and implementation

The original calendar ranking calculation iterates all verified disciplinary zeros for every player and validates/converts the same effective week repeatedly. This is O(P*Z) work even for expired zeros and retired players. Scope/duplicate verification already precedes the block. Evaluate each zero in its original input order once, reject invalid/future dates as before, group active zeros by player, sort each group by zero_id, and provide empty tuples for the remaining player IDs. Complexity O(P+Z+sum(group sort)). All original zeros still hashed; no change to hash, prior-rank tie breaks, source checks, timing, zero expiry, Best N rules or publication. Empty roster with nonempty zeros is rejected by existing owner validation before this block. Future zero for a retired player is still rejected. Scope checks precede date checks, as in baseline.

Own cProfile on one complete candidate (1000 players, 3000 results, 100 zero records): 565646 total calls / .213948s -> 165248 / .080292s. _ordinal 119173 -> 19273 calls, exactly 99900 redundant calls eliminated. Profiling times separate from ordinary measurements.

## Source and correctness

Used prior round 6 local source-exact ranking module and common dependency excerpts (original RunCalendar ordinal, original replay_scope, ranking policy definitions). Baseline full module trimmed length 14193 FNV-1a b9e5ac78; isolated B length 14300 FNV-1a d4ba40b7. Verified B's exact source fingerprint against connector-derived patch before commit. No full checkout or genuine native Saved fixture. CPython 3.13.5, Pydantic 2.13.5. Both run the complete ranking calculation and original canonical input hash; no earlier optimization included.

36 existing differential scenarios per variant (72 snapshots each, reload validation) passed with identical digest efaed6d0b3e4641b9efc68e46ebee6c7a413916b205864078363ab2af5b10ef5. Additional 126 cases, including 81 error comparisons (exact exception type and message) and 45 valid pairs of consecutive snapshots (90 snapshots per variant). Tests include W52/61/80, 3 seeds, expired/retired/empty/reversed groups, future/invalid dates and error precedence, duplicate IDs, foreign and unknown owners, empty roster with zero. Identical digest dde7210f5e214e93f1adf47ab0d86cd987824dbfd9c5b1c047a0b3c4076015a8. New pytest regression added, not run as repository-import test in full checkout.

## A/B results

1000 players, 3000 resolved results, W61, seed 1986, two consecutive snapshots across a season boundary, best_n=15. Three fresh processes per variant per scene alternating AB/BA. Full calculation + both snapshot fingerprints timed; prep and reload separately. RSS process peak measured before reload. Same deterministic fixtures, 0/20/100/1000 disciplinary records; 1000 is deliberately a stress scenario, not an observed native distribution.

| Zeros | Variant | Wall s | CPU s | Prep wall s | Prep CPU s | Peak RSS MiB | Reload wall s |
|---:|---|---:|---:|---:|---:|---:|---:|
|0|A|.184426|.182117|.080470|.080165|114.632812|.077003|
|0|B|.175666|.175631|.086135|.085977|114.652344|.067040|
|20|A|.200902|.200904|.075744|.075746|114.750000|.076097|
|20|B|.150847|.150854|.091875|.091877|114.757812|.075938|
|100|A|.335486|.334455|.078071|.077979|115.480469|.062031|
|100|B|.171099|.171090|.068559|.068556|115.453125|.075964|
|1000|A|1.930320|1.929851|.085876|.085878|122.675781|.086778|
|1000|B|.234596|.234603|.095757|.095759|122.683594|.089481|

0 zeros -4.75% wall, noisy overlap, no demonstrated improvement or regression. 20 zeros -24.92%, samples slightly overlap; promising but limited. 100 zeros -49.00% (1.96x). 1000 zeros -87.85% (8.23x). Peak RSS practically unchanged; no RAM reduction claim. No whole-season speedup claim.

Raw wall samples:
- 0 A .184426,.149320,.187320; B .160790,.182014,.175666
- 20 A .200902,.182974,.210433; B .144478,.183555,.150847
- 100 A .349520,.335486,.325543; B .171099,.174468,.153439
- 1000 A 1.899941,2.026783,1.930320; B .234596,.237192,.212060

Identical serialized pair digest and all four fingerprints for each size across all six runs:
- 0: 85c5b713b96e9e90d197b9b32d262a33225bbbad3dd3fa5f3bcb43eb01031b5c
- 20: ce27e04d03785722c1fd5adf7290bda1961682a2c53141da7ee166b2b44f99ff
- 100: 31b51bee0b967d8ed6d39567dd13758b4f725e6ec6dcdd4e7b08243037f3a376
- 1000: c349eabc622170d2c70c2dd1a13be3187e8dad29ca47f0182314918d96b18bb2

## Reproduction

Copy both scripts to one neutral directory outside disposable worktrees. A = common baseline. B = baseline + only this round's runtime block (cherry-pick only this commit or apply the block if conflict; ensure original input hash, original ordinal and replay_scope). No shared workflow changes.
```bash
H=/absolute/path/benchmark_full_calendar_ranking_experiment.py
V=/absolute/path/verify_disciplinary_zero_experiment.py
for x in A B; do
  PYTHONPATH="/path/to/$x/src" python "$H" --verify
  PYTHONPATH="/path/to/$x/src" python "$V"
done
for z in 0 20 100 1000; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do PYTHONPATH="/path/to/$x/src" python "$H" --n 3000 --zeros "$z"; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_disciplinary_zero_experiment.py
```
Next: measure genuine zero record distribution and profile ranking on an actual native fixture if accessible; otherwise choose another independent hypothesis. Zero-heavy gains cannot be extrapolated to runs with no disciplinary history. Draft stays open, no shared baseline/CI mutation.
