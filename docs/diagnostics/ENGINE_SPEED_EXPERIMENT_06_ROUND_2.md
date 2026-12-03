# Experiment 06 / round 2 — bounded canonical ranking input hashing

**DO NOT MERGE.** Independent of round 1 / #1982. Baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `affd82b1b4f0c715f4b00301688136211d68f058`. The actual calendar_official.py file is byte-identical to the common baseline before this change. A/B only compares the baseline canonical hash expression with the new helper; neither invokes ordinal.

## Hypothesis and implementation

The calendar ranking candidate hashes all resolved input models, including expired and unranked records. The baseline eagerly builds every nested model_dump JSON dict/list, then one complete JSON string and UTF-8 bytes. These transient representations overlap at scale. Keep exactly the same canonical stream (sort_keys=True, compact separators, default ensure_ascii=True) but emit sorted top-level keys and 128-item JSON array chunks into SHA-256. Sorted references are still O(n); serialized working set is bounded by the largest batch, not the complete history. No caching, dropped records, modified sporting rules, altered input schema, new dependency or changed fingerprint format. Legacy ranking and snapshot hash code remain unchanged. Master §17.4, §18.1, §31.18 require preserving exact history/identity.

Own cProfile, 10,000 results + 1,000 players + 20 zeros: baseline 0.104 s (JSON encoding 0.041 s, model_dump 0.041 s); B 0.056 s (encoding 0.021 s, model_dump 0.020 s). Same 11,020 model_dump calls. These are isolated samples, not native transition profiling.

## A/B results

Linux x86_64 shared container, CPython 3.13.5, Pydantic 2.13.5. Seed 1986, 1,000 players, 20 disciplinary zeros, mixed ranked/unranked, abandoned, explicit/null validity, escaped and non-ASCII IDs; W61 metadata. Same shuffled model inputs. Five fresh processes per variant/size, alternating AB/BA. Wall and process CPU measured for hash including sorting, dumps and final digest. Fixture generation separately timed; peak process RSS includes fixture and imports. No candidate-only precomputation.

| Results | Variant | Hash wall s | CPU s | Fixture prep wall s | Prep CPU s | Total wall incl prep s | Peak RSS MiB |
|---:|---|---:|---:|---:|---:|---:|---:|
| 10,000 | A | .092415 | .092422 | .125982 | .125986 | .222126 | 121.355469 |
| 10,000 | B | .055095 | .055099 | .116726 | .116735 | .170810 | 109.515625 |
| 100,000 | A | 1.056705 | 1.056646 | .667230 | .666946 | 1.737690 | 322.261719 |
| 100,000 | B | .580669 | .580461 | .620328 | .619728 | 1.197756 | 229.136719 |

At 100k: hash wall -45.05%, total wall -31.07%, peak RSS -93.125 MiB (-28.90%). At 10k: hash wall -40.38%, RSS -11.84 MiB. Shared-host noise is visible, preparation identical in algorithm; do not attribute preparation variation to the optimization.

Wall samples:
- 10k A: .097581, .096143, .092415, .083722, .057619; B: .055095, .058868, .056963, .054084, .052317
- 100k A: 1.000247, .994045, 1.056705, 1.152290, 1.070460; B: .564031, .576707, .619575, .603016, .580669

All digests identical within sizes:
- 10k: `0274a2ad2fa096dcbbb1d85e73691a03560814e1fa6be4e49a691a0abfe84595`
- 100k: `935489553e7bfddc9cd605e67e7477433866dff83a8c6b1fcc1f8eecff24a224`

19 direct differential cases passed (0,1,127,128,129,255,256,257,1000 results with/without zeros, plus entirely empty inputs). New full candidate differential tests cover serialization, consecutive snapshot fingerprints and load validation; not run in full checkout.

## Reproduction

Repository clone unavailable (DNS failure for github.com). Executed local helper exactly as committed and copied Pydantic model declarations from pinned calendar_official.py and FrozenInput from official.py. Baseline function is the same hash expression, receiving metadata directly. The checked-in benchmark uses real repository model imports instead of copied declarations. No real saved fixture or production service, no full candidate timing, no restart/Save evidence. RSS is process-wide, not a measured native Save peak. No claim that actual history at W13/W16 contains 100,000 ranking records.

On Linux full checkout:
```bash
export PYTHONPATH=src
H=scripts/benchmark_ranking_input_fingerprint_experiment.py
python "$H" A --verify
python "$H" A --n 10000 --profile
python "$H" B --n 10000 --profile
for n in 10000 100000; do
  for i in 1 2 3 4 5; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do python "$H" "$x" --n "$n" --seed 1986; done
  done
done
python -m pytest tests/domain/test_calendar_official_ranking.py tests/domain/test_ranking_input_fingerprint_experiment.py
```

For isolated native A/B, use baseline `be945627247998984b065050d9f473dd9bd172cd` plus ONLY round 2 commit (cherry-pick onto disposable worktree), not round 1; run existing profile_native_official_ranking harness on an identical real snapshot, record input cardinality, fingerprint and wall/CPU/RSS. Next concrete step: examine canonical hashing with large native payloads only after checking whether this isolated optimization is relevant to observed source cardinalities; if checkout still unavailable, investigate another independent source-level hypothesis and collect new proof rather than rerunning this benchmark. Draft stays open, no shared workflow edits.
