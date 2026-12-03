# Experiment 06 / round 14 — avoid repeated played-history tuple construction when freezing global slots

**DO NOT MERGE.** Baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `361ea9c678303ffe0658d0080743dd050e4e94c9`. The actual global slot module was identical on both refs before this change. Only the sequence assignment kernel is changed; no earlier optimization included in the benchmark.

## Hypothesis

freeze_slot numbers each sorted scheduled match using len(checkpoint.played_continuations). The v13 GlobalCompetitionCheckpoint property constructs a new tuple from root plus accepted historical matches on EVERY access. Within one numbering pass the exact v13 owner is unchanged. Read its history length once for a nonempty scheduled list, retain the original per-item evaluation for other owner types (including fork views) and make no reads for empty input. Preserve sorted match order, sequence, model_copy, match identity, all authority and validation steps. No persistent memo, no change to global slot schema or match simulation. As with all such reuse, source mutation by concurrent external code is not supported; real reducer integration still needs checking.

## Executed evidence

Local Linux CPython 3.13.5 / Pydantic 2.13.5. Standalone benchmark uses verbatim body of GlobalCompetitionCheckpoint.played_continuations and original sequence comprehension, transcribed from the pinned source; local candidate mirrors the committed helper. Synthetic Pydantic Match with only match_id and sequence, stub GlobalSlot and sporting-week envelopes, no actual Signed checkpoint or match engine. No full repository checkout or real fixture; actual new pytest test not executed here. 93 differential cases passed: 90 combinations of 0/1/7/100/1000 historical matches, 0/1/2/7/32/128 new matches, 3 seeds, plus 3 fallback cases with a deliberately changing property. Exact serialized outputs, sequence order, input nonmutation and fallback read counts checked.

Profile: 3000 historical matches plus 7 root matches, 32 scheduled matches, 10 repetitions. 320 -> 10 calls to played_continuations, 960320 -> 30010 tuple generator calls, 320 model_copy calls in both. cProfile cumulative 0.277 -> 0.013s, not ordinary timings.

## A/B measurement

3000 historical matches plus 7 root matches, 100 repetitions per process, seed 1986, three fresh processes per variant per scene alternating AB/BA. Fixture built before timing; digest after timing. Peak RSS process-wide includes fixture/imports. No native freeze_slot timing. The 32-match case is a stress scenario, not measured production frequency.

| Scheduled matches | A wall s | B wall s | A CPU s | B CPU s | A peak MiB | B peak MiB |
|---:|---:|---:|---:|---:|---:|---:|
|1|.010950|.011394|.010951|.011394|95.640625|95.636719|
|4|.048273|.012503|.048275|.012503|95.636719|95.632812|
|32|.356985|.017176|.356980|.017176|95.640625|95.648438|

4 matches: 3.86x, 74.10% less time, approximately 0.358 ms saved per numbering invocation. 32 matches: 20.78x, 95.19% less time, approximately 3.398 ms saved per invocation. Single match +4.05%, overlapping samples; no demonstrated non-regression. No meaningful peak RSS difference. These are small absolute isolated savings; not overall slot freeze or season speedup.

Raw wall samples:
- 1 A .012399,.010950,.010765; B .012016,.010871,.011394
- 4 A .042548,.048273,.049006; B .010665,.012802,.012503
- 32 A .344380,.356985,.449885; B .015370,.017235,.017176

All 18 process digests matched within scenario:
- 1 c1fd951d0b24beccb5ce876c46d36d972450cf72ce42391afce73714e21835dd
- 4 70d849dfbd71a1a7231d46fa4469ae3f9e9c2e73a5ebedcaa7c7972f2077f063
- 32 c37659a870c0260f12b3a9727938855984adcda26bd8b88728ed417d0d89a714

## CI and reproduction

Previous Fast CI run [47074132044](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47074132044) backend critical job is now completed/cancelled, not a passing integration run. No workflow changed or dispatched. New focused test uses actual v13 class with synthetic root and monkeypatched read counter; no actual native integration run here.

```bash
H=scripts/benchmark_global_slot_sequence_experiment.py
python "$H" A --verify
for k in 1 4 32; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do python "$H" "$x" --k "$k" --reps 100; done
  done
done
python "$H" A --profile --reps 10
python "$H" B --profile --reps 10
PYTHONPATH=src python -m pytest tests/domain/test_global_slot_sequence_experiment.py tests/domain/test_calendar_global_slot_contracts.py
```

Actual native gate: disposable common baseline and only round 14 runtime patch; run real freeze/accept/restart tests on a real v13 history, check ordered slot payload, sequence, fingerprint and authoritative replay. Measure actual scheduled match count and history length before prioritizing. Next: one further independent hypothesis or isolated real correctness gate if available. No shared workflow/base edits. Draft stays open.
