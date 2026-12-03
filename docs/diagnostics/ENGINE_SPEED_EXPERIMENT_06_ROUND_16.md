# Experiment 06 / round 16 — size-gated Tour hash assembly

**DO NOT MERGE.** Follow-up to round 15, not a twelfth independent optimization. Shared baseline `be945627247998984b065050d9f473dd9bd172cd`; unconditional stream B `adc48671bde0e11f758d62c7863a7ad083193a73`. New C replaces that prototype's assembly with an experimental 1 MiB gate. A/B/C use only the selected Tour function, no other experiment changes. The independent source-level hypothesis is whether small input joins and large input streaming can coexist without significant regression.

## Implementation and limits

Keep already encoded arrays as lists of byte references. Estimate total array encoding size by sum of part lengths plus punctuation (conservatively overcounts a nonempty array by one byte). Below 1 MiB use original joining; otherwise stream canonical fragments exactly as round 15. The gate concerns the three arrays, not static root/body bytes, and does not limit cache retention. Added scan has O(number of elements) cost. Threshold chosen for this experiment, not calibrated against native Tour telemetry. No changed serializer, cache bounds, memo eviction, authority, canonical digest or persisted format. Do not integrate unconditionally before genuine replay evidence.

Local exact source functions: A 2597 chars FNV-1a 30f2d38a; B 2987/48fbad6a; C 3560/97a918fb. Executed locally by copying the round 15 exact baseline and generating B and C via assembly replacements. Same synthetic Pydantic Tour/Entry models as round 15 (three arrays, Unicode, escaped strings, 20 integer scores). 320 differential cases: four cache caps, four element counts, five payload sizes, four successive reorder/truncation/reuse states; every A/B/C hash equals canonical full hash, ordered memo entries equal; subclass fallback equal. No complete checkout or Saved fixture. Extended repo harness uses AST extraction of A/B/C from git/checkout; that repo harness and extended pytest file were not executed here. Local equivalent did run.

## Measurements

Linux CPython 3.13.5, Pydantic 2.13.5. Seed 1986. Three fresh processes per variant per scene, orders ABC/CBA/BAC; 45 completed process runs. One multi-scene command timed out after 24 completed runs; continued the missing final three in that scene, not duplicate samples. All hashes identical within each scene. A = shared baseline joins, B = round 15 unconditional stream, C = hybrid. Warm time is the stated number of helper invocations with populated encoding memo, excluding outer identity-cache short circuit, fixture construction and final canonical verification. Peak RSS sampled before final full hash. Encoded byte count is distinct memo payload bytes; here each element is unique. Cold/CPU/RSS medians below. Times across scenes have different repetition counts.

| Elements per array / payload chars / warm reps | Encoded bytes | Variant | Cold wall s | Cold CPU s | Warm wall s | Warm CPU s | Peak MiB |
|---|---:|---|---:|---:|---:|---:|---:|
|256/128/30|186321|A|.007094|.007094|.010379|.010382|96.011719|
|256/128/30|186321|B|.008875|.008875|.010134|.010136|95.511719|
|256/128/30|186321|C|.008242|.008241|.010814|.010816|96.011719|
|256/1024/20|874449|A|.016412|.016412|.029382|.029385|102.011719|
|256/1024/20|874449|B|.014454|.014454|.019827|.019831|99.261719|
|256/1024/20|874449|C|.016227|.016227|.025078|.025081|101.742188|
|256/2048/10|1660881|A|.031937|.031934|.038348|.038328|108.839844|
|256/2048/10|1660881|B|.032957|.032959|.023694|.023699|103.511719|
|256/2048/10|1660881|C|.033720|.033722|.026203|.026207|103.511719|
|256/16384/5|12670929|A|.232641|.232634|.135307|.135277|200.964844|
|256/16384/5|12670929|B|.164701|.164543|.055338|.055221|164.761719|
|256/16384/5|12670929|C|.107702|.107705|.058488|.058494|164.640625|
|2048/128/10|1495638|A|.065480|.065304|.048696|.048701|111.800781|
|2048/128/10|1495638|B|.052101|.052103|.027333|.027337|106.132812|
|2048/128/10|1495638|C|.058001|.058003|.035564|.034479|106.136719|

Warm wall raw samples (A/B/C):
- 256/128: .014037,.010379,.009881 / .011710,.009540,.010134 / .010814,.011331,.010580
- 256/1024: .029382,.025993,.029911 / .019827,.019834,.018094 / .024976,.025078,.026658
- 256/2048: .053342,.038348,.036772 / .023694,.029894,.016712 / .026203,.030813,.018501
- 256/16384: .152630,.130749,.135307 / .076213,.055338,.051702 / .058488,.054871,.080552
- 2048/128: .057193,.048696,.045651 / .027979,.027333,.026927 / .037893,.035564,.025888

Digests in scene order:
- c016de53b376c813860b674e7475562de30899d6adaa738a1f3f3223c8189a14
- a8038b81dc063c456c1505b4c34329d465d3a15e4f70943f12e67e573a257aca
- 0a28537571918a6cfe5d1bd314abf95ebbd20fd01a9b0d54f755488725aaeb97
- 7d2d96b4853358361ab94a13f962a56477e4c057098e0157da65adfe1686292c
- 18b1249a0cce1b89b48292d573f03afc4900c1b9a60c9114e020a7696e0ee255

Largest C vs A: 2.31x warm, -56.77% wall, -36.324219 MiB / -18.07% peak RSS; B slightly faster warm (2.45x), similar RSS. Smallest C vs A +4.19% warm with overlapping samples, no established non-regression; unconditional B was also competitive in this new series. Near threshold C improves over A, but B faster in all five median warm comparisons. Many-small-elements stress C slower than B, showing gate scan overhead and noise. The hybrid does NOT establish superiority to unconditional streaming, and cannot prove small-input speed recovery versus baseline. Preserve as alternate experimental prototype; prefer actual data-driven decision before integration. No whole-engine speedup claim.

## Reproduction

Run in experiment checkout with baseline and round 15 commits available. Harness reads only target functions (A/B from pinned refs; C from working tree). A real isolated C worktree must apply the combined round 15 + round 16 Tour-function replacement against common baseline, not import all other experimental changes.

```bash
H=scripts/benchmark_tour_stream_hash_experiment.py
python "$H" C --verify
for scene in '256 128 30' '256 1024 20' '256 2048 10' '256 16384 5' '2048 128 10'; do
  read -r n size reps <<< "$scene"
  for order in 'A B C' 'C B A' 'B A C'; do
    for v in $order; do python "$H" "$v" --n "$n" --size "$size" --reps "$reps"; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_tour_stream_hash_experiment.py
```

Next: actual native Tour element size/hit distribution and isolated replay/Save/restart evidence, if available. Otherwise stop tuning synthetic thresholds and choose one independent hypothesis or correctness audit. Keep Draft, no shared workflow/base changes.
