# Experiment 06 / round 18 — reuse group standings and bracket within completed-group projection

**DO NOT MERGE.** Shared baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `4091defa2e62b86a6e83ce04f65d3e10164587e4`. The targeted calendar_groups.py file was byte-identical (connector source text) at both refs. A/B only this independent runtime change.

## Hypothesis and implementation

completed_group_result first calls group_plan, which builds standings from all finished group receipts and, for hybrid formats, constructs the bracket. If all matches are present, completed_group_result then reconstructs the same standings and bracket from the same authority, accepted dict and decisions. Replace this duplicate pure derivation with an internal _group_plan_with_evidence returning (plan, standings, bracket). Public group_plan still returns the exact plan tuple. No draw/incomplete group returns (plan, None, None); unresolved tie and missing playoff outcomes preserve existing early returns. The existing actual group standings builder, tie resolution, bracket builder, points calculation, result validation, serialized fields and input objects are not modified. No cache, no persisted schema/authority changes. The implementation assumes the actual builders are deterministic and do not mutate inputs during this synchronous projection; verify against real production fixture before integration.

## Executed local evidence

Python 3.13.5 Linux x86_64. Exact pinned source functions transcribed and compared to connector via trimmed text length and FNV-1a:
- original group_plan 1227/d180280; completed_group_result 3660/5f74b9cd
- candidate group_plan + helper 1492/17b7e6a3; completed_group_result 3577/663f414d.

Executed these complete functions locally using deterministic stand-ins for standings/bracket/points builders, accepted match envelope, and output model constructors. **Not actual sporting authority or real builder performance.** The stand-ins deliberately include walkover/retirement receipts, a controllable unresolved tie, invalid result and missing evidence. Actual production Pydantic validators and real match engine not executed. Exact stand-in serialized outputs or exception type/message compared; plan output separately compared. 864 result cases + 864 plan cases passed, spanning 2/4/8/16 entrants, group-only/hybrid, 9 modes, 3 seeds, zero/positive points, original/fork owner. Outcomes: 288 constructed results, 432 None, 144 ValueErrors. Across result calls A/B standings invocations 1104/672, bracket invocations 816/480. In each of the 288 successful completions exactly two -> one standings and bracket calls; in incomplete, tie or invalid cases the reduction depends on how far original execution got. No attempt to claim stronger actual error precedence for mutable or nondeterministic builders.

## Short structural A/B timing (illustrative, stand-ins only)

200 repetitions per process, 3 fresh processes/variant/scene alternating AB/BA, seed 1986, synthetic single round robin followed by one final, no actual authority replay. Timing includes entire copied completed_group_result function with substitute builders. Fixture construction and final JSON digest excluded. Peak RSS process-wide includes imports/fixtures. All digests match within each scene. The meaningful result is eliminated duplicate calls, **not** the timing of the stand-in builders. No native wall/CPU/RSS performance claim.

| Entrants | A wall s | B wall s | A CPU s | B CPU s | A peak MiB | B peak MiB |
|---:|---:|---:|---:|---:|---:|---:|
|4|.006996|.004889|.006996|.004888|94.258|94.137|
|16|.101282|.084220|.101246|.084221|94.273|94.262|
|32|.642115|.515498|.642075|.515453|94.887|94.762|

Each run 400 -> 200 calls to each of standings/bracket. Raw wall samples:
- 4 A .006414404,.007655264,.006995784; B .004889088,.004796870,.005032432
- 16 A .124694901,.101281862,.100245690; B .084220405,.080944516,.087325675
- 32 A .642114893,.632046229,.698548443; B .515497918,.557114462,.487227264

Serialized stand-in result digests:
- 4 f4aad7a4be84bf7bf44e139a15770d6dce4f44fa7714826bb6d943cbf866c391
- 16 89f66d7431d0dc29955e064a8ef2b195c00b89d07d3b0f33013283602ff965c3
- 32 858469da5d9c8b27875c5f0d465195f957ac041b1db13657a6626a3e7b0219d2

## Reproduction and limitations

Local script loaded separately transcribed functions; checked-in equivalent extracts only these AST nodes from pinned Git baseline and current checkout. No full repository checkout, actual native fixture or full pytest execution available. New test imports the actual standings builder and existing schedule_three/played fixtures, exercises the helper and public plan, but is unrun in real checkout. No workflow changed or dispatched.

```bash
H=scripts/benchmark_group_evidence_reuse_experiment.py
python "$H"
for n in 4 16 32; do
  for i in 1 2 3; do
    if ((i%2)); then v='base candidate'; else v='candidate base'; fi
    for x in $v; do python "$H" "$x" "$n" 200; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_group_evidence_reuse_experiment.py tests/domain/test_calendar_native_groups_contract.py tests/domain/test_native_group_slot_dependencies.py
```

Actual native gate: common baseline versus baseline + only this commit; real group-only/hybrid results, tie resolution, withdrawal/RET, repeat projection, Save/restart. Compare complete typed result payload/fingerprint, standings/bracket fingerprints, wall/CPU/peak RSS; profile actual builders and call frequency. Do not equate 50% fewer builder calls with 50% less engine time. Next: if real fixture unavailable, independent hypothesis or correctness audit. Keep Draft; no shared baseline/workflow mutation.
