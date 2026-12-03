# Experiment 06 / round 11 — narrow empty Health profile copy

**DO NOT MERGE.** Baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `5d7786f957eb11ee569b2d94e8610f491fd77b1d`. Native Health transition module was identical on both refs before this change. A/B only the local copy kernel, excluding all earlier prototypes.

## Hypothesis and choice

advance_native_health_week creates a freshly validated CalendarHealthProfile for every player via model_dump_json / model_validate_json. Fresh initial Health has empty profiles by construction. For exact PlayerHealthProfile or CalendarHealthProfile instances, restrict a direct constructor to the exact three-field layout, ASCII string ID of valid length, exact empty tuples for records/consequences and absent extra/private data. Both profile validators and normal construction still execute. Explicitly supply all fields, preserving fields_set. No profile identity sharing or validation skipping. Nonempty, Unicode, subclass and malformed data retain the original path. First variant without ASCII guard failed exact exception parity on a deliberately bypassed surrogate string: JSON serialization error versus Python ValidationError. Rejected; guard restored the legacy path. The narrow guard incurs overhead and future schema/serializer changes must be reviewed.

## Source and correctness

Local git ls-remote failed DNS: Could not resolve host github.com. Local copy of actual model definitions from pinned health.py/calendar_health.py, original FrozenInput and RunWeekPosition, calendar dependency excerpts from previous rounds. PlayerHealthProfile 2930 chars/FNV-1a c5119f9d; CalendarHealthRecord 647/4c92c7bc; CalendarHealthProfile 1328/7fc95d16 matched exactly. PermanentHealthConsequence and PlayerHealthRecord differ in whitespace only by normalized text check (whitespace-stripped 573/4961b178 and 1856/a6f2ab3a respectively). Local benchmark uses exact copy expression and helper logic; not full transition. RankingWeek minimal matching fields and ordinal. 3,130 comparisons passed: 3,120 ordinary model copies, equality, identical JSON and fields_set, distinct output object; ten malformed/subclass/model_construct cases compare success payload or exact exception class/message. All benchmark digests identical per scene. Checked-in script imports actual domain models/helper, not executed via full repository checkout; added focused pytest tests, not run there.

cProfile of 10,400 copies (90% ASCII empty, 10% Unicode empty): original model_dump_json and model_validate_json called 10,400 times each, candidate 1,040 each; 9,360 normal constructors. Instrumented cumulative loop ~0.140s both; more Python calls in candidate, so do not claim instrumented speedup.

## A/B measurement

Linux container CPython 3.13.5, Pydantic 2.13.5. Seed 1986, 1040 profiles, 50 repetitions per process (52,000 copies), three fresh processes/variant/scene alternating AB/BA. 10% of IDs deliberately non-ASCII. Nonempty mix randomly sampled with specified probability; active calendar injury. Wall/CPU includes new dict construction and copy/validation, excludes fixture creation, digest. RSS process peak includes fixture/imports. Both variants wrap the copy operation in a function for the benchmark; historical inline dict-comprehension vs actual helper invocation may reduce measured gain. No native Health carry, actual snapshot history or Save measurement.

| Nonempty probability | Variant | Median wall s | CPU s | Peak MiB |
|---:|---|---:|---:|---:|
|0%|A|.276474|.276475|96.898438|
|0%|B|.231820|.231511|96.890625|
|10%|A|.350884|.350892|97.773438|
|10%|B|.294618|.294610|97.769531|
|100%|A|.945814|.945800|102.644531|
|100%|B|.915387|.915388|102.648438|

0%: −16.15% wall, 1.19x, absolute ~0.893ms per roster. 10%: −16.04% wall, 1.19x. 100%: fallback path, overlapping samples; no demonstrated speedup or non-regression. Initial single-run 100% control was slower, so cannot assert no regression. No meaningful peak RSS difference. A small isolated improvement; not a priority over more substantial candidates without measured native call counts.

Raw wall samples:
- 0 A .259245,.276474,.321127; B .231820,.211595,.232798
- 10 A .326372,.350884,.435556; B .268365,.294618,.305641
- 100 A .860333,1.114972,.945814; B .847470,.989173,.915387

SHA-256:
- 0 c519f83d2a8d4b28827741c9c0745fef3a90ea031a2009d31677b56e52ec5dce
- 10 7dd56f3dc19c94533a12a9c1199eddc60d112fdbfbae4f90c391fb476f7dbc08
- 100 8e67eebea98b077ecebd7016962c781d5d0eaa17fc0bb4d5face3d4d60e0b5b2

## Reproduction on a full checkout

Copy scripts/benchmark_health_empty_copy_experiment.py into a neutral directory. A = common baseline. B = baseline + only round 11 runtime commit. No earlier experiment changes.
```bash
H=/absolute/path/benchmark_health_empty_copy_experiment.py
PYTHONPATH=/path/to/B/src python "$H" B --verify
for pct in 0 10 100; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do PYTHONPATH="/path/to/$x/src" python "$H" "$x" --pct "$pct" --reps 50; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_health_empty_copy_experiment.py
```
Next: if real native Health fixture available, measure empty profile fraction, full carry/validation and complete replay, verify exact fingerprints and errors; otherwise investigate another independent hypothesis. Do not present this as a whole-engine improvement. Draft open, no shared baseline/CI mutation.
