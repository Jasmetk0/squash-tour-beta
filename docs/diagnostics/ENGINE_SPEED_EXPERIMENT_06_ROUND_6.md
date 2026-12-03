# Experiment 06 / round 6 — full calendar ranking candidate evidence for round 2

**DO NOT MERGE. No new runtime optimization.** Parent `7f4edb17d84695c0be2f8c37c428fbb7c5946c60`. Isolate round 2 (`8ba323e576b9fa03bbd1d1d3279f08c54a9a17a4`) against common baseline `be945627247998984b065050d9f473dd9bd172cd`. This round measures both consecutive complete calendar ranking calculations, not only input hashing.

## Source and limitations

Local git ls-remote still failed with DNS ("Could not resolve host: github.com"). Retrieved complete calendar_official.py from pinned baseline, copied to local package and verified exact trimmed source length/FNV-1a. Applied only round 2 hash replacement locally; compared full candidate text against the pinned round 2 file using the same check. Helper and unchanged baseline replay_scope module also verified:

| Module | Characters | FNV-1a |
|---|---:|---|
| calendar_official baseline | 14193 | b9e5ac78 |
| calendar_official candidate | 13963 | d4e7b670 |
| input_fingerprint | 1436 | be59d399 |
| replay_scope baseline | 3461 | 71ba7789 |

FrozenInput and OfficialRankingPolicy declarations copied from baseline official.py; relevant RunCalendar methods (validation, metadata parsing/serialization, original ordinal and season_to_calendar, default factories) copied from baseline, unrelated methods omitted. Both variants use exactly the same dependency excerpts and baseline replay scope. No optimization from rounds 1, 3 or 5 included. FNV check is transcription evidence, not cryptographic authentication. Complete ranking module executed, not complete repository or actual saved run. No authoritative historical input ledger, no native transition/Save/restart. Synthetic fixtures include valid resolved model objects but placeholder source hashes.

## Correctness

36 cases per variant (W52/61/80, result counts 0/1/127/128/129/257, zero counts 0/3, 17 players, seed 1986). Two consecutive candidates per case, crossing season boundary; all 72 snapshots per variant loaded again using load_calendar_official_ranking_candidate with expected fingerprint; equality and previous_fingerprint chain asserted. Combined SHA-256 of all input/snapshot fingerprints and full serialized payload digests:
`efaed6d0b3e4641b9efc68e46ebee6c7a413916b205864078363ab2af5b10ef5` in both A/B.

Fixtures include shuffled inputs, retired players, ranked/unranked and completed/abandoned results, null/explicit validity, non-ASCII and escaped IDs, expiring disciplinary zeros. The separately committed repository integration tests remain unexecuted in full checkout.

## Measurement

Linux CPython/Pydantic 2.13.5 environment. 1000 players, 20 disciplinary zeros, W61, seed 1986, best_n=15; 10k or 50k resolved results. Same deterministic fixtures. Three fresh processes per variant/size, alternating AB/BA. One command timeout after 11 completed runs; only missing final 50k B run repeated separately. Table includes all completed samples. Kernel wall/CPU includes both complete calculations, prior candidate validation, model construction and both snapshot fingerprints. Fixture preparation excluded, recorded separately. Process peak RSS sampled after both calculations, before separate load-validation measurement. Imports included in peak RSS. No candidate-only precomputation.

| Results | Variant | Wall s | CPU s | Prep wall s | Prep CPU s | Peak RSS MiB | Reload wall s |
|---:|---|---:|---:|---:|---:|---:|---:|
|10000|A|.549413|.549417|.163763|.160743|149.066406|.319934|
|10000|B|.512732|.512739|.133140|.133144|147.531250|.223111|
|50000|A|2.563425|2.560596|.573865|.573867|325.695312|1.023125|
|50000|B|2.175196|2.169957|.517083|.517087|291.593750|.906245|

50k: wall -15.14% (1.18x), CPU -15.26%, peak RSS -34.10 MiB (-10.47%). 10k: wall -6.68%, RSS -1.54 MiB (-1.03%); overlapping wall samples, weak evidence. Fixture generation and reload logic are unchanged; timing differences there are not attributed to candidate. No claim of whole-engine speedup. At 50k second snapshot contains 941 rows/14100 counted results; at 10k 941 rows/4377 counted results. Real input cardinality unknown.

Wall samples:
- 10k A .582377,.549413,.499780; B .512732,.523530,.475498
- 50k A 2.493401,2.605278,2.563425; B 2.151391,2.175196,2.224322

Full serialized payload digests equal across all six runs for each size; all four fingerprint values also equal:
- 10k `e68e2b407e32055c657573432698bfdb7a28b2b001560d5f6f3d22657955a3e6`
- 50k `d637a8e23bc451d14762ff1950752515ab5e5311a9911d1870b4642bcf6deb48`

## Reproduction

Copy scripts/benchmark_full_calendar_ranking_experiment.py to a neutral directory outside both disposable worktrees. A = common baseline. B = baseline plus only round 2 commit (cherry-pick, no round 1). Do not use shared branch or change workflows.

```bash
H=/absolute/path/benchmark_full_calendar_ranking_experiment.py
PYTHONPATH=/path/to/A/src python "$H" --verify
PYTHONPATH=/path/to/B/src python "$H" --verify
for n in 10000 50000; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do PYTHONPATH="/path/to/$x/src" python "$H" --n "$n"; done
  done
done
```
The local equivalent used two separately named exact ranking modules and common dependency excerpts; the checked-in harness defaults to importing the full repository module. Next: no repeat of the same benchmark. Native saved fixture A/B if available, otherwise investigate another independent bottleneck with a measurable source-level hypothesis. Draft open, no shared baseline or workflow edits.
