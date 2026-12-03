# Experiment 06 / round 20 — index first frozen slot per Edition

**DO NOT MERGE.** Shared baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `c9d64f9cbe8d60bff60f6b7859cc578e1a2d6292`. The targeted completed_tournaments function is textually identical at both refs (other experiments changed different functions). A/B only this independent local index, no earlier changes.

## Hypothesis and implementation

For each completed historical knockout, completed_tournaments scans slots from the beginning until a scheduled item with matching Edition is found, even when the per-Edition memo already contains its result. For sequential historical Editions, this lookup grows quadratically with history. Lazily build a local edition_id -> first slot mapping on the first completed legacy knockout. Use setdefault in existing slot/item order so the first slot identity, memo key and source selection remain unchanged. For missing source use the exact old next(...) expression to preserve StopIteration. No index if whole-history memo hits, no complete legacy result, or only canonical/group results. Canonical and group builders, original result validation, authority, hash, and memo policy untouched. On fully typed frozen scheduled items each Edition ID is a string; malformed model_construct objects with missing or unhashable Edition IDs elsewhere in the history may fail earlier because index construction visits all items. This is not a claim of exact error ordering for arbitrary invalid Python objects. Real validator/replay and object immutability still need verification.

## Executed evidence

Linux x86_64 CPython 3.13.5. Copied complete pinned function into local base.py, 4539 chars FNV-1a 8070c884, verified against connector source. Generated candidate 4938 chars/797f36d1, verified against committed replacement. Executed both complete functions with SimpleNamespace substitute slot/authority/result/policy/award builders; canonical/group stand-ins return None. No production validation, actual MatchEngine, Signed history or real group/canonical sporting calculation. 720 differential calls across 0/1/7/32 editions, 3 seeds, complete/partial/missing-source/shuffled/mixed paths, original/fork owners, no memo/private memo, repeated and extended histories. Exact JSON result or exception type/message and ordered memo keys equal. Full missing-source behavior checked, duplicates of scheduled Edition naturally present throughout slot history. New pytest file uses actual module and real edition authority fixture with synthetic slots and manually primed memo; not executed in full checkout.

Profile of one projection with 250 completed Editions and one new empty slot, warm per-Edition memo and cold whole-history memo: 170387 -> 15012 profiler-reported function calls; any() 156375 -> 250; next() 250 -> 0; index setdefault 1250 entries plus 250 existing edition-memo setdefault calls. No result builders invoked in measured projections. Profile cumulative wall ~.096 -> .004 s (instrumented, not ordinary timings).

## A/B measurement

Seed 1986, alternating 3/7 historical knockout matches per Edition, one accepted/scheduled match per slot. Each process primes the per-Edition memo with one full projection, then times 10 calls with distinct new empty trailing slots, deliberately missing whole-history memo but hitting every per-Edition memo. Fixture, priming, final serialization/digest excluded from timing; process peak RSS includes them except final digest. Three fresh processes per variant/scene alternating AB/BA. 250 Editions/1250 slots is a stress case; production distribution and cache hit ratios unknown. Benchmark contains fake result models, but the measured history scan and memo lookup use exact production function bodies.

| Editions | Variant | Median wall s | CPU s | Peak MiB |
|---:|---|---:|---:|---:|
|1|A|.000090035|.000088352|93.761719|
|1|B|.000082003|.000080019|93.765625|
|50|A|.016744754|.016746169|94.382812|
|50|B|.002019317|.002018064|94.382812|
|250|A|.356457003|.356447725|97.007812|
|250|B|.012679809|.012679494|97.011719|

50 Editions: 8.29x; approximately 1.47 ms saved per projection. 250: 28.11x / -96.44% wall; approximately 34.38 ms saved per projection. One Edition times negligible and overlapping; no demonstrated speedup or non-regression. No meaningful peak RSS difference, but index adds O(distinct scheduled Editions) references locally. No overall engine, cold real projection, Save or replay speedup established.

Wall samples:
- 1 A .000107181,.000090035,.000077216; B .000079559,.000096925,.000082003
- 50 A .017005114,.016173086,.016744754; B .001950494,.002390544,.002019317
- 250 A .361844527,.348213213,.356457003; B .013153400,.012679809,.010103988

All 18 process digests match within each scene:
- 1 093510438ba5142cc4e5cbcb44b31628a903368290a0e8412b70d493491dc7e3
- 50 cd81cdf7e3a2c446c50421a25f14a16064fcba19205b1982d3f7dae3c73d7d77
- 250 eeb38aca163fd5e2c931d52fb63a617623bc5f37c1e4850663fb64f571ce63fe

## Reproduction and integration gate

Local harness read the two verified standalone function files. Checked-in equivalent uses AST extraction of the baseline and checkout; that full checkout harness/new pytest not run locally. No full checkout or genuine fixture, no new workflow dispatch or edits.

```bash
H=scripts/benchmark_completed_tournament_slot_index_experiment.py
python "$H"
for n in 1 50 250; do
  for order in 'A B' 'B A' 'A B'; do
    for v in $order; do python "$H" "$n" 10 "$v"; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_completed_tournament_slot_index_experiment.py tests/domain/test_calendar_global_slot_contracts.py
```

Actual gate: common baseline versus baseline + only round 20 src/tests patch. Real historical legacy, canonical and group Editions, original/fork ownership, incomplete/forged source inputs, full typed result payload/fingerprint, replay and restart; measure real projection frequency, historical slot/Edition counts, memo miss rates and wall/CPU/peak RSS. For a history dominated by new canonical/group Editions the new index may have little benefit. If real fixture unavailable, prioritize candidate triage or a new independent hypothesis rather than repeating this synthetic benchmark. Draft stays open, no shared baseline/workflow mutation.
