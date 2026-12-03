# Experiment 06 / round 8 — share unchanged immutable sporting attribute values

**DO NOT MERGE.** Baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `86a6fbcc24cd566fdf63952bee08b9bcd02f8b26`. The actual changed file is identical on these refs before the round 8 patch. No earlier optimization executed in A/B.

## Hypothesis and implementation

The native develop_and_recover kernel constructs a new 57-element attribute tuple and 57 new pairs for each nonretired player every week, even when only a few values change. Retained developed/recovered histories therefore own many identical immutable pairs. Reuse an existing pair only when its value is unchanged and the pair/name/value have exact built-in tuple/str/int types. If the original container is exactly a tuple and every pair is reused, reuse the complete tuple. Mutable or noncanonical pair containers fall back to constructing a fresh pair. Model copies, field updates, clamp, age comparisons, stateless rolls and their order remain unchanged. No model or ledger deduplication, no cross-player cache, no persistence schema change. Same number of model copies and hashes. Native sporting intake also calls this kernel.

## Source and correctness

Local standalone benchmark uses exact kernel copied from common baseline, verified trimmed length 3912/FNV-1a 6daa4aa9. Candidate function length 4248/FNV-1a 4668c04f matches committed patch. PlayerSportingRecord copied from baseline including validator and deepcopy definition (2394/e49c115f); _roll (221/eafbcebf) and age_in_run_years (283/7e244f7a) exact, common original calendar methods, canonical 57 names/groups transcribed, original FrozenInput. Synthetic policy/World/week/checkpoint envelopes; source fingerprint fixed per week, not real checkpoint hashing. Dependency excerpts rather than full checkout; DNS block from earlier rounds remains unresolved. No full repository pytest execution.

54 differential four-week cases at 17 players: W52/61/80, seeds 1986–1988, annual rates 0/1098/10000, official and nonofficial. All developed/recovered serialized digests equal. Additional mutable-list-pair bypass test: original and new outputs equal, output pairs exact tuples; mutating original list afterward does not change new output. 34 JSON round-trip row validations passed on that case. Separate regression test uses actual repository imports, not run here. In profile of 1040 players, four weeks, both variants executed 95223 rolls and 7124 model_copy calls. cProfile cumulative kernel 0.630s vs 0.638s; instrumentation shows no established CPU reduction in that profile.

## A/B measurement

CPython 3.13.5, Pydantic 2.13.5, Linux x86_64 container. 1040 players, W61, seed 1986, mixed ages 16–43, initial random attributes/forms, provisional rate 1098/244, retirement at 40, fixed played counts. 1/4/12 sequential weeks with both developed and recovered populations deliberately retained alongside original. No real saved ledger or serialization during measured kernel. Three fresh processes per case/variant, alternating AB/BA. Wall and process CPU measured over development/recovery loop, excluding fixture construction, subsequent digest and object census. Peak RSS sampled before census and serialization, includes initial fixture and imports. Unique live pair/tuple counts measured by object identity after loop while all populations still live, not summed allocation count. No native ownership/lifetime claim.

| Weeks | Variant | Median wall s | CPU s | Peak RSS MiB | Live distinct pairs | Live distinct attribute tuples |
|---:|---|---:|---:|---:|---:|---:|
|1|A|.052677|.052672|106.386719|110181|1933|
|1|B|.054001|.054003|102.886719|59407|1152|
|4|A|.205969|.205965|123.636719|262314|4602|
|4|B|.193881|.193599|109.761719|59722|1427|
|12|A|.804861|.804653|169.765625|666615|11695|
|12|B|.619938|.619919|127.886719|60339|1988|

12 weeks: peak RSS −41.878906 MiB (−24.67%), unique pair count −90.95%, attribute tuple count −83.00%; wall −22.98% (1.30x). One week median wall +2.51%, overlapping samples; four week −5.87%, also overlap. Profile showed no CPU gain in instrumented kernel. Treat memory/object retention improvement as primary result, not a proven general speedup. Savings rely on actual retention of immutable shared values and can disappear on JSON roundtrip, deepcopy or reconstruction. In this synthetic trace attributes rarely change. Actual history ownership and effect on native Save/Inspect/transition/restart unmeasured.

Wall samples:
- 1 A .065883,.045255,.052677; B .043401,.057625,.054001
- 4 A .247253,.205266,.205969; B .193401,.207169,.193881
- 12 A .879248,.804861,.698708; B .668932,.619938,.596846

All output digests match:
- 1 `65d39ffa598c3499b690b16b0133d316b2d218b5f731f8a1380ab0a49ceb3e0b`
- 4 `4f51bbcc185cc2001cd9a9cc45e66e1c9b11f0d5e259e0b61508d6426a81d20f`
- 12 `07d3d81575f5b9ae90ae10d5084d76f19c6c5bb99551fada700790ff329e8468`

## Reproduction on a full checkout

Copy scripts/benchmark_sporting_attribute_sharing_experiment.py into a neutral directory, use common baseline and only round 8 runtime commit applied in disposable B worktree. The script imports actual repository model/kernel and uses the same synthetic envelope/fixture; local benchmark used the verified source excerpts. Compare every digest in order.
```bash
H=/absolute/path/benchmark_sporting_attribute_sharing_experiment.py
for x in A B; do PYTHONPATH="/path/to/$x/src" python "$H" --verify; done
for w in 1 4 12; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do PYTHONPATH="/path/to/$x/src" python "$H" --weeks "$w"; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_sporting_attribute_sharing_experiment.py
```
Next: isolated native A/B with same actual saved run; census retained attributes before/after validation, deep copies, Save and restart; check fingerprint equality and actual RSS. If no fixture, investigate next independent hypothesis rather than repeat same synthetic benchmark. Draft stays open, no shared baseline or CI changes.
