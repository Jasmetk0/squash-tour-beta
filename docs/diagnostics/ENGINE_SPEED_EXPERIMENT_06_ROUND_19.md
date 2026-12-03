# Experiment 06 / round 19 — shorten duplicate-result key lifetime

**DO NOT MERGE.** Shared baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `344c5e9504543cc0891e4656f477d6df97d6300a`. The targeted duplicate-result block is textually identical on both refs; other earlier ranking changes are excluded from A/B. The candidate adds a single `del keys` immediately after the existing duplicate check. No validation, order, sporting input, canonical hash format or persistence change. The original list and its tuple keys otherwise remain bound until the function returns, overlapping downstream hashing and output construction. Deleting the local binding preserves the existing duplicate and unknown-player error precedence; no new cache.

## Executed evidence

Linux x86_64 CPython 3.13.5, Pydantic 2.13.5. Local source-exact CalendarRankingWeek/Player/Result classes (trimmed 1004 chars, FNV-1a 1f144b2f, compared to pinned connector source), exact FrozenInput and original duplicate/known-player block and canonical input hash expression. The intervening ordinal, zero, ranking and snapshot calculations are **omitted**. Thus this is a lifetime overlap microbenchmark of validation and original eager canonical input hashing, not the complete ranking calculation; no round-2 streaming or round-7 optimization included. One branch selects `del keys` in the local kernel. 117 differential cases (6 sizes, 3 seeds, normal, reversed, duplicate player/token, duplicate result, unknown player and duplicate+unknown) passed; equal digest or error type/message. Checked-in reproduction script imports actual models but is not executed in full checkout. New regression test also not run in full checkout; DNS remains blocked.

## A/B measurement

1000 players, 10k or 100k synthetic resolved results, seed 1986, three fresh processes per variant/scene alternating AB/BA. The same fixture is constructed before timing, with a shared pair of valid week objects. Wall and process CPU cover validation and input hash assembly. Peak RSS sampled before additional object census. Census separately measures shallow list + pair tuple sizes (not string data or total deep heap). No actual native Saved fixture. 100k is a stress case; production frequency not established.

| Results | Variant | Median wall s | Median CPU s | Prep peak MiB | Peak RSS MiB | Live key container bytes before hash |
|---:|---|---:|---:|---:|---:|---:|
|10000|A|.076397|.076400|107.132812|122.886719|645176|
|10000|B|.070720|.070717|107.136719|122.503906|0|
|100000|A|.854233|.851900|217.515625|360.457031|6400984|
|100000|B|.989945|.989619|217.511719|353.531250|0|

100k: -6.925781 MiB / -1.92% process peak, with roughly 6.10 MiB of shallow key containers no longer bound at hashing. Median wall +15.9%, overlapping samples; no demonstrated speedup or non-regression. At 10k the RSS difference is small (-0.38 MiB); timing samples overlap. The allocation cost itself is unchanged, only lifetime shortened; allocator reuse/retention matters. This is a low-priority memory-only candidate. The original duplicate-check peak itself is not reduced. Earlier round-2 streaming hash reduces downstream allocations, which may change the peak overlap, so **do not add these RSS savings to round 2**.

Raw wall samples:
- 10000 A .089045473,.062257095,.076397259; B .054533296,.070835883,.070719940
- 100000 A .854232653,.973612954,.842802479; B .989945450,1.015789016,.896325110

All 12 process digests match within each scenario:
- 10000 96eb96ba15e04c2a70d8c068a824be62fa8814315f15597bfee4183a3071ac78
- 100000 5eaf528154634c2580c963a7c9fad02e4121501debc7e1bd961dc2d806ba62bf

## Reproduction and next step

Copy the benchmark to a neutral directory and use common-baseline model imports, not the cumulative candidate branch. Local equivalent uses exact model excerpts verified above.
```bash
H=/absolute/path/benchmark_ranking_key_lifetime_experiment.py
PYTHONPATH=/path/to/baseline/src python "$H"
for n in 10000 100000; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do PYTHONPATH=/path/to/baseline/src python "$H" "$n" "$x"; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_ranking_key_lifetime_experiment.py tests/domain/test_calendar_official_ranking.py
```
For actual integration test use common baseline + only the one-line runtime change. Measure full ranking with real historical inputs, same candidate bytes/fingerprint, validity/duplicate errors, wall/CPU/peak RSS. If full checkout remains unavailable, do not repeat synthetic measurements; prioritize actual validation or another independent hypothesis. No shared workflows changed or dispatched, Draft remains open.
