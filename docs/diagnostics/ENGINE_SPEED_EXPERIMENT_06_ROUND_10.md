# Experiment 06 / round 10 — incremental canonical v11 prefix hashing

**DO NOT MERGE.** Baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `b50d464d02432e5aee9eafbbe01a399967653f40`. The actual changed validator module was identical on these refs. A/B only the prefix algorithm; all earlier runtime changes excluded.

## Hypothesis

CalendarNativeSportingCheckpoint.validate_native_chain calls canonical_hash on a growing prefix of native_weeks on every iteration. Repeated canonical JSON serialization and UTF-8 conversion of each already processed week cause quadratic serialization work. Keep the existing JSON-mode body dump, all original chain comparisons and the final prefix hash. Serialize each week once with the exact canonical_hash settings (sorted keys, compact separators, ensure_ascii=False). Extend one SHA-256 state with each week; copy its state and append the unchanged canonical suffix to obtain each historical prefix digest. Static suffix (including source_checkpoint) is encoded once but hashed for each prefix, so its repeated hashing remains. No hash format, authority, replay, validation or persistence change. Single-entry fast path uses the same canonical encoder as baseline.

## Source and correctness

Local standalone benchmark copied exact canonical_hash from baseline run_packages.py; uses baseline sporting kernel and real PlayerSportingRecord definitions previously retrieved in round 8, synthetic four-roster JSON bodies, no authentic checkpoint. Helper as committed: trimmed length 1450 FNV-1a ae8d69f7, local file SHA-256 f6182775c05c56954dce49977c3f810a50ba5c76dc6b6269a0466bfccb880602. Extracted validator method, dedented without decorator: baseline 1330 chars / 0e66ca6b, B 1311 / 1021414c, both checked against connector patch. Executed both exact method bodies with synthetic SimpleNamespace chain fixtures. 59 comparisons (51 expected errors) matched return/exception type/message, including first/last prefix corruption, scope, missing first birth, week, roster and lifecycle. 79 separate helper differential cases, 593 prefix hashes matched (reordered keys, Unicode/escaped strings, floats, empty/single/multi weeks, synthetic four-roster bodies). Existing real domain tests are targeted for reproduction but not executed; DNS blocks clone. No genuine Saved fixture or actual authority replay validated locally.

Own cProfile 128 players, 12 prefixes: baseline .765 s including .625 s JSON encoding and .104 s string UTF-8 conversion; B .094 s including .087 s JSON encoding, .001 s string conversion. Profile timing separate from uninstrumented measurement.

## A/B results

Linux CPython 3.13.5, Pydantic 2.13.5. Seed 1986, 128 players, four weekly rosters of 57 attributes, 1/4/12 weeks. Three fresh processes per variant/scene alternating AB/BA. Body preparation outside timed section, measured separately. Peak RSS process-wide includes imports and prepared body. All prefixes hashed and collected, wall/CPU includes serialization and hashing, not checkpoint model_dump itself or other validator work. Same fixture from baseline development kernel, no round 8 sharing. Synthetic body approximates serialization volume; it is not a valid Signed history.

| Weeks | Variant | Wall s | CPU s | Prep wall s | Prep CPU s | Prep peak MiB | Peak MiB |
|---:|---|---:|---:|---:|---:|---:|---:|
|1|A|.022538|.022541|.081814|.081816|99.265625|103.656250|
|1|B|.011036|.011040|.059230|.059232|99.261719|103.632812|
|4|A|.104837|.104836|.105726|.105729|107.511719|123.054688|
|4|B|.035974|.035858|.108976|.108979|107.511719|109.511719|
|12|A|.794211|.792453|.274234|.274240|129.308594|174.406250|
|12|B|.089867|.089762|.279241|.276043|129.265625|131.265625|

12 weeks: 8.84x, −88.68% wall; −43.14 MiB (−24.74%) process peak. 4 weeks 2.91x; −13.54 MiB. Single week overlapping noisy samples and essentially same algorithm, no proven gain. Raw wall:
- 1 A .022538,.025363,.012321; B .021925,.011036,.010982
- 4 A .133046,.091740,.104837; B .037386,.035974,.032366
- 12 A .794211,.810232,.686717; B .087752,.098006,.089867

All prefix lists equal across six runs per size. Aggregate SHA-256:
- 1 cac99e07977487594c6d7ec9d18f5b42f99430994e02aaefd5519534ac11a2b8
- 4 47a79f2c34b5fa43acbc7d52ca3bfae3caada1523f59715fe48060255d52e102
- 12 054ed3746f9bc4e74244f53318bd9afcd35b84949a3806f1218170ed412be0bb

No full checkpoint validation timing, native v11 frequency/size distribution, v12 benefit, Save/restart or entire simulation speedup claim. Static suffix bytes cost additional memory when the root is very large; benchmark root is one roster, not the full actual v1-v10 owner. Need measure actual root sizes.

## Reproduction

Copy this round's benchmark and round 8 benchmark fixture script into a neutral directory, A = common baseline and B = baseline + only round 10 runtime changes. No other changes in B. Local benchmark used retrieved source excerpts; the checked-in harness imports actual repository model/kernel.
```bash
H=/absolute/path/benchmark_native_week_prefix_experiment.py
PYTHONPATH=/path/to/B/src python "$H" B --verify
for w in 1 4 12; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do PYTHONPATH="/path/to/$x/src" python "$H" "$x" --weeks "$w"; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_native_week_prefix_experiment.py tests/domain/test_calendar_native_sporting_checkpoint.py
```
Next: on isolated actual v11 fixture compare validator wall/CPU/peak RSS, full checkpoint payload/hash, forged-prefix rejection and full authoritative replay/restart; profile real root size. If native fixture still unavailable, investigate another independent hypothesis, not a repeat of this synthetic trace. No shared workflow/base edits; Draft open.
