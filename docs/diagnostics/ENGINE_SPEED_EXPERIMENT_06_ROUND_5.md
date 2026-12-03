# Experiment 06 / round 5 — bounded replay cache FIFO eviction

**DO NOT MERGE.** Independent runtime hypothesis. Baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `078b4c172fb92e43ddea9aba9db640c9da1f63c3`. The full replay_scope.py file was identical on both refs before this change. It imports only stdlib, so unlike earlier rounds this test executes the entire exact source module, not extracted functions or surrogate domain models. Git checkout still unavailable (DNS: could not resolve github.com). Source copied from GitHub connector, verified length 3461 and FNV-1a 71ba7789 excluding final newline. Local baseline SHA-256 d8989eb440875e94ce723dd5e387be11bf707375c4f5233f6ed507aeadfa2808; final candidate SHA-256 7d8709897cd435825144bc226e3e2345d7799228af709d32d86fb4947ca17616 (local files with final LF).

## Hypothesis and choices

The three bounded memo dictionaries in replay_scope.py evict the oldest entry via pop(next(iter(values))). In CPython, repeated deletion of early entries leaves holes that a new iterator must traverse. After saturation this causes rising scan cost. Preserve exactly the current FIFO policy (NOT LRU), cache bounds (16384 entries each), strong reference ownership, identity checks, failure behavior and ContextVar scope. No new cache hits, no bypassed validation, no persistent changes.

Own cProfile 60k synthetic iterations, all three caches: baseline 1.728s, next() .683s / 130850 calls; OrderedDict .877s, final deque variant 1.104s. Instrumented times separate from ordinary measurements.

A first prototype used OrderedDict with popitem(last=False), but increased peak RSS by ~3.86 MiB in churn. Selected a second prototype: keep ordinary dicts, lazily create a deque of key references only when the corresponding cache first overflows. Append only on new keys; overwrite retains insertion order. FIFO removal uses popleft then dict.pop. Queues hold keys, not model objects. Each queue is bounded by the associated map under normal use. No queue exists for a map that never overflows. Checked connector search for active_memo consumers: birth-history consumer uses separate key, no observed direct mutation of bounded maps. Search coverage is not a full repository audit; any future direct mutation of these private dictionaries would violate queue invariant, so full review remains required.

## Exact behavior
10,000 seeded differential operations for each prototype vs baseline at caps 0/1/7/32, all returned values and ordered dictionary items matched after each operation. Nested scope identity, scope reset, exception rethrow, strong reference retention and release on eviction passed. All benchmark runs match checksum, compute counts and final sizes. New full-repo regression tests and reproduction harness added; repository-import tests not executed locally. Direct module differential harness executed locally against the exact copied module.

## A/B measurement
Linux x86_64 AMD EPYC 9V74, CPython 3.13.5. Five fresh processes per variant/scene alternating AB/BA. 80,000 iterations, identity_value + identity_values + already_checked/remember_checked; cheap deterministic compute, isolates cache overhead. Hot: 2,048 repeated keys, no overflow. Churn: 80,000 unique keys per map, each map capped at 16,384. Same synthetic Item inputs. Wall/CPU includes all cache operations, excludes fixture creation, import and scope teardown; RSS sampled while caches live and includes input pool/process. Separate baseline samples for each prototype.

| Variant / trace | Wall s | CPU s | peak RSS MiB |
|---|---:|---:|---:|
| A for OrderedDict / hot | .213062 | .213021 | 95.789 |
| OrderedDict / hot | .217200 | .217198 | 96.133 |
| A for OrderedDict / churn | 1.472711 | 1.471267 | 120.273 |
| OrderedDict / churn | .258810 | .258759 | 124.133 |
| A for final / hot | .227508 | .227513 | 95.898 |
| Final deque / hot | .227046 | .227052 | 95.898 |
| A for final / churn | 1.530991 | 1.528691 | 120.273 |
| Final deque / churn | .284917 | .284922 | 120.277 |

Final churn 5.37x / -81.39% wall, +0.004 MiB measured peak (noise). Hot -0.20%, not a meaningful difference. The deque has real extra storage (roughly 8 bytes/key plus deque blocks), even though this process-wide peak measurement does not resolve it. No actual RAM reduction claim. OrderedDict was faster in its own series but added overhead; not selected.

Raw wall samples:
- OrderedDict hot A .213062,.211611,.224332,.275943,.210778; B .2172,.21256,.247621,.220535,.202595
- OrderedDict churn A 1.392016,1.472711,1.509568,1.462211,1.504247; B .25881,.28061,.244569,.256726,.267101
- Final hot A .211908,.27252,.211088,.255952,.227508; B .223769,.23084,.260341,.227046,.215379
- Final churn A 1.530991,1.550987,1.429541,1.448609,1.637657; B .310248,.284917,.266911,.277535,.306855

Checksums: hot 490622720, compute counts [2048,2048], map lengths [2048,2048,2048]; churn 19199840000, compute counts [80000,80000], lengths [16384,16384,16384]. Exact differential checks are stronger than these benchmark checksums. No real replay fixture, no evidence of how frequently native replay saturates all three maps, no total simulation speedup claim. Full native profile necessary. This change is worthwhile only where cache churn materially contributes to elapsed time.

## Reproduction on a full checkout
```bash
H=scripts/benchmark_replay_fifo_experiment.py
python "$H" base --verify
python "$H" base --n 60000 --profile
python "$H" candidate --n 60000 --profile
for mode in hot churn; do
  for i in 1 2 3 4 5; do
    if ((i%2)); then v='base candidate'; else v='candidate base'; fi
    for x in $v; do python "$H" "$x" --mode "$mode" --n 80000; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_replay_fifo_experiment.py
```
The checked-in harness loads the baseline via git show and candidate from checkout; local equivalent loaded the source-exact files directly. The OrderedDict alternative is described above, not included in production changes. Native A/B: common baseline + this runtime commit only, same saved checkpoint, instrument per-cache misses/evictions/peak entries and elapsed replay wall/CPU/RSS, verify all output fingerprints, restore/restart. Next if real fixture inaccessible: another independent hypothesis or source-exact round 2 candidate proof. No shared CI, no merge.
