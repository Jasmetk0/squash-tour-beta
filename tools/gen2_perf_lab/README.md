# Deep Performance Laboratory · blocks 1–8 · HOLD

Anchor `0320f71255990451645d081be006a4d7ee0c7156`, 28 December 2026.
Tooling only. No engine selection, RNG, sporting model, native build source, storage,
CI or release changes. Keep raw databases, profiles and generated careers private.
Use disposable checkouts and fresh processes. No long run or CI is authorized here.

## What to measure first

[Phase I](../../docs/testing/GEN2_DEEP_PERFORMANCE_20261227.md) observed 21.15 s of
match work inside 24.13 s of profiled W05 slot applications. The control rallies
already have some native batching. Block 4 isolates repeated logit work in
`_simulate_hidden_control_rally` and measures the number of Python log lookups.
Keep full-output fingerprints, float order and all RNG draws.
Use the same sporting stream on both sides. Do not compare legacy wall per match
with v3 wall per match. Reject the previously inconclusive direct-mapped writer and
decoded batch trials unless new attribution changes the question.

[Phase II](../../docs/testing/GEN2_PHASE_II_20261227.md) reported W18 B1 open
60.94 / 76.30 s wall and Save 0.59 s. At W13 on the earlier profiled build,
45.34 / 50.80 open seconds were checkpoint decode. Those are different segments.
First separate `_decode_cp`, event validation, compaction, re-encoding and slot
verification from the first Admin read. Count inflated bytes, header reads, window
events, runtime digest entries and retained heap. Look for changes in those counts
on identical Saved bytes before proposing any cache. Recheck with the current
closed-season mode. A large window, allocator high-water mark, per-process cache,
and surviving references have different remedies.

[Antigravity and coordinator correction](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8124687375)
place 14.41 GiB in an earlier ATP diagnostic. The 329 MB archive was S1 W18.
Neither establishes a baseline here. [Football Heritage research](https://github.com/Jasmetk0/squash-tour-beta/pull/2463)
suggests scoped lookup lifetimes and bounded buffers. Only a bounded, independently
written ranking experiment is included. No third-party code or assets. No changes
to Portable, compressed envelopes, trust, checkpoint verification or archive layout.

## Offline controls

From the repository root with Node 20. No npm install. The self-test consumes the
20 historical four-leg sets in [#2348](../../docs/testing/results/gen2_recovery_2348.json)
and negative cases. The archive stores one identity per case. Reusing that identity
exercises arithmetic and parsing only. It cannot re-authenticate individual legs.

```sh
node tools/gen2_perf_lab/test.mjs
```

Recalculated historical `series.wide`, 160 players, B1/B2 means for
`fef139a58e0b465b76a5b03f97e88ba1737f4462`. Synthetic W52, W11 at each depth.
Ready = fresh + inspect. Wall in seconds, peak in MiB across the worker.

| Ordinal | Fresh | Inspect | Ready | Restore | Peak | L5 inspect bytes read |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 1.58 | 4.36 | 5.94 | 1.00 | 258.1 | 36,212,978 |
| 62 | 2.66 | 8.41 | 11.07 | 4.05 | 259.4 | 121,842,988 |
| 114 | 3.27 | 13.96 | 17.23 | 5.99 | 267.9 | 210,230,210 |
| 166 | 4.25 | 19.05 | 23.30 | 10.22 | 267.8 | 294,338,801 |

The repeated final pair in `repeat160` gives 20.06 s ready and 9.08 s Restore.
The L5 counter measures uncompressed content traffic, not physical disk reads.
This motivates measuring inspect separately. It does not show a leak or predict FAX.

## Short Linux reproduction

Use an isolated virtual environment with the repository dev dependencies.
Run from the root of the lab checkout. Keep PYTHONPATH specific to each checkout.
Record CPU, OS, Python, dependencies, native build hash and flags with each run.
Use a clean shell without inherited optimization overrides.

```sh
export PYTHONPATH="$PWD/src:$PWD" PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0
export SQUASH_GEN2_SLOT_WORKERS=1 SQUASH_GEN2_MATCH_WORKERS=0
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MAX_READERS=1
export SQUASH_GEN2_PROFILE=fast
export SQUASH_COMPILED_CANONICAL=off
python tools/build_gen2_canonical.py --check || python tools/build_gen2_canonical.py
python tools/build_gen2_canonical.py --check
python -m pytest -q tests/experiment_gen2/test_perf_lab_*.py tests/experiment_gen2/test_closed_ranking.py
python -m tools.bench_gen2_ranking_input --mode time
python -m tools.bench_gen2_ranking_input --mode alloc
python scripts/profile_match_engine_phases.py set --no-alloc --json
```

The K-22 probe uses the real L5 projection on synthetic closed SQLite fragments,
0 to 32,768 results. It compares current `ranking_input` with chunked SHA-256 over
the same sorted ASCII-escaped bytes. 64 KiB is a trial buffer budget, flush after a
complete row. Ranking inputs include expired results. Both paths still authenticate
the projection. The cold read and extension are A controls. Only identical warmed
projections participate in ABBABAAB. Allocation timings are excluded. Compare
medians and raw legs. Reject digest drift, increased time without a justified memory
tradeoff, or gains that vanish during a real Week Transition. No production switch.

The MatchEngine timer is now scoped to one scenario including failures. CPU
profiling, allocation tracing and clean timing require distinct runs. Use
`python scripts/benchmark_match_engine.py set --repeats 2` for a short timing
control. Use the existing `tools.rng_v3.benchmark` after its own native build for
Python/C++ comparisons within each RNG contract. Keep full logs and check for skips.

### Generated W11 recovery fixture only

Create the input once using the pinned A checkout, with the same environment and
verified native extension. Use only a temporary path with adequate free space.
The explicit last argument is essential. The generator CLI defaults to 166 weeks.

```sh
LAB="$PWD"
A=/absolute/path/to/clean-0320f712
B="$LAB"
D=$(mktemp -d)
export D
(cd "$A" && PYTHONPATH="$A/src:$A" python - <<'PY'
import os
from pathlib import Path
from tools.make_gen2_recovery_depth import generate
generate(Path(os.environ["D"]) / "fixture", players=72, last=10)
PY
)
probe() {
    root=$1
    shift
    (cd "$root" && PYTHONPATH="$root/src:$root" python "$LAB/tools/bench_gen2_recovery.py" \
      "$D/fixture/10.sqlite" --age 9 "$@")
}
probe "$A" --mode profile --fork > "$D/profile.json"
probe "$A" --mode retention > "$D/retention.json"
```

Use the **same lab script** for every leg. The tools imported via PYTHONPATH
come from each respective tree. Verify helper equivalence. There is no engine
change in this block, so A vs lab is an A/A noise control. Run the following
only on the small generated input. Replay stays opt-in. Larger snapshots,
extended simulation and CI require separate owner approval.

```sh
probe "$A" --fork --replay > "$D/A1"
probe "$B" --fork --replay > "$D/B1"
probe "$B" --fork --replay > "$D/B2"
probe "$A" --fork --replay > "$D/A2"
node tools/gen2_perf_lab/cli.mjs recovery "$D/A1" "$D/B1" "$D/B2" "$D/A2"
```

Fork is from the clean **restored** HEAD and is followed by a fresh runtime on
the child pointer. Restore persistence is inside Restore. Replay is from root with
the primary runtime still resident. Use the separate replay memory tool on a
private copy for standalone peak. The process RSS peak is cumulative. Linux
`/proc/self/io` is sampled around phase diagnostics, includes measurement traffic,
and omits child processes. rchar/wchar count logical transfers. read_bytes and
write_bytes are kernel storage counters, affected by caching. Missing I/O is
unavailable, never a zero. SQL tracing only covers connections created while
profiling. cProfile timings overlap and omit other threads.

The retention worker traces three open/close cycles on one private copy, with
explicit GC after close. Block 6 adds a separate untraced RSS worker. Examine live traced bytes,
tracer overhead, frozen objects, RSS and window counts together. The collector,
interpreter and trace itself perturb the measurement. Growing RSS alone is not
evidence of retained Python objects. This test does not measure continuous play.

## Existing FAX endurance streams

```sh
node tools/gen2_perf_lab/cli.mjs endurance existing.jsonl
node tools/gen2_perf_lab/cli.mjs endurance A1.jsonl B1.jsonl B2.jsonl A2.jsonl
```

Use one complete contiguous JSONL stream per worker from `tools/bench_fax_endurance.py`.
Verify matching host, fixture, seed, flags, horizons, RNG and native writer before
comparison. Never mix the earlier rally counter with this hardened harness.
No partial week intersections. Weekly heads and workload counts must match across
legs. New telemetry checks every expected played ID and log cardinalities using
the same conditions as the Saved log inventory. It cannot replace independent
checkpoint authentication, physical log inventory or semantic Replay.

Season changes use full adjacent sporting seasons only. Compare workloads and
slot seconds per rally alongside wall, Save, RSS, DB, WAL and serializer traffic.
Save is nested in action timings. The residual includes discovery and instrumentation
and may be slightly negative from rounding. Changes in file footprint and RSS
start after the first observed week. WAL reuse can hide growth between samples.

Treat both-higher or both-lower as direction only. Use paired differences and
within-build spreads, repeat the reverse order if noisy. No arbitrary percentage
gate. A performance claim needs agreement beyond A/A variation on a relevant
workload, unchanged outputs and independent recovery checks. For further probes,
separate application history ordering in K-27, portfolio scans by planned edition
count, Finals reads and compression CPU. Keep workers fixed until serial attribution
is clear. Then vary a single worker setting and measure process-tree memory too.

## Block 2 · split overview and history

The fast profile normally enables HISTORY_ON_DEMAND. Earlier results with full
history included in the first Admin response must be attributed to their own
configuration. On the [historical #2350 archive](../../docs/testing/results/gen2_admin_2350.json)
the following are arithmetic means of B1/B2 for one reader, candidate
`e9a7f92daa49483af54d4f27fdf0ce587c1f0cdc`. Use the case in
`series[group][case].legs[leg].samples` and response bytes from
`identities[case].responses.first[1]`. For each case the archived first and repeat
response witnesses agree in HTTP status, length, raw SHA-256 and canonical hash.

| Group / case | First GET s | Repeat GET s | L5 bytes first | L5 bytes repeat | Response bytes |
|---|---:|---:|---:|---:|---:|
| final / career10 | 2.73 | 0.061 | 25,612,304 | 717,675 | 164,739 |
| final / career62 | 5.43 | 0.055 | 73,900,717 | 1,296,425 | 187,622 |
| fax / career114 | 8.75 | 0.066 | 123,186,088 | 1,980,130 | 218,980 |
| final / career166 | 11.91 | 0.073 | 172,365,855 | 2,691,041 | 247,712 |
| fax / wide62 | 6.73 | 0.103 | 121,842,988 | 2,489,002 | 299,501 |
| final / wide166 | 12.04 | 0.124 | 294,338,801 | 4,878,262 | 385,038 |
| isolated / fax | 43.62 | 2.607 | 818,656,563 | 78,815,692 | 4,099,818 |

The archive group named fax also contains synthetic W52 cases. Only the
isolated/fax row here is the 1,040-player pilot. For the six W52 cases, the
input, Run, Branch, source HEAD pair, checkpoint, Tour, facts and lineage agree
with #2348 at the corresponding player count and ordinal. That does not make
the timings interchangeable. #2350 measured HTTP, #2348 a direct endpoint.
A fast repeat demonstrates reuse on a fixed state. It does not imply the
cold load can skip validation, nor measure a production speedup in this block.

### Same-build paired probe

After creating the short W11 input above, hold all other flags constant.
Use the same checkout A for all four legs. One reader matters because L5
counters omit child processes. In bash, in the same shell as the probe function:

```sh
for leg in A1 B1 B2 A2; do
    case "$leg" in A*) demand=0 ;; B*) demand=1 ;; esac
    SQUASH_GEN2_HISTORY_ON_DEMAND="$demand" probe "$A" --mode overview > "$D/view-$leg.json" || break
done
node tools/gen2_perf_lab/cli.mjs overview "$D"/view-{A1,B1,B2,A2}.json
```

This is a direct Admin endpoint benchmark on private copies. In A the first
inspection eagerly returns all evidence. In B it returns an overview, followed
by one request per season in catalogue order and a repeat of the first season.
`ready_s` is startup plus first response. `expanded_s` adds all unique detail
calls. Both exclude client decoding, normalizing and checking the output, and
the repeat. Parsing and retaining responses between calls can perturb RSS.
Do not use this experiment for a memory limit or browser latency claim.

The identity comparison uses the entire common visible projection, including
disjoint Edition evidence and sorted contribution lists with duplicates.
The eager state is reduced to the same exposed fields, retaining the last
ranking, comparing counts of omitted receipts and earlier rankings. This is
not byte equality of the omitted arrays. The catalogue itself must agree
between both B legs. Verification requires a fixture with closed Editions.
Use ordinary recovery mode for authenticated checkpoint and full Replay.

### FAX endurance measurement corrections

Before trusting any timings, run the focused tests above. This extra control
creates two pre-season weeks, no full season and no played matches. Use a fresh
private path and a verified native build. Check the summary for completed status,
a nonempty L5 timing map, verified Restore to rev-000001, a matching Replay
head, the original revision, steps and revision count. Keep the existing memory
and disk guards. These checks cover the observer plumbing only.

```sh
python -m tools.bench_fax_endurance run --label control --leg A1 \
  --db "$D/mini.sqlite" --jsonl-out "$D/mini.jsonl" --json-out "$D/mini.json" \
  --planned-seasons 2 --target-ordinal 2 --restore-target-rev rev-000001 --full-replay-audit
```

The runner releases simulation references before sequential recovery. Its
reopen is a new runtime in the same process, unlike a fresh recovery worker.
Replay uses a separate store. Its timer excludes a second integrity check
against authenticated ancestry. Process peak includes that check. Before
Finals the default Restore target can be absent, which now has its own status.
A safety or deadline stop skips subsequent recovery and exits with code 2.
Weekly JSONL and SQLite paths must be distinct. Comparison outputs must be new.

Weekly timing includes checking match logs. The reverse iterator follows the
checkpoint's existing event order and stops as soon as the due IDs are accounted
for. An observer set retains already seen IDs and the runner retains weekly rows.
Use `observer_match_ids` and observed weeks when interpreting memory trends.
Compare like harnesses. The time, logical traffic and heap effects of the
instrumentation changes are unmeasured pending Python execution.


## Block 3 · RNG attribution and Cup control

Offline checks and replay of archived **measurements**, from this checkout.

```sh
node tools/gen2_perf_lab/rng_test.mjs
node tools/gen2_perf_lab/cup_test.mjs
node tools/gen2_perf_lab/cli.mjs rng docs/testing/GEN2_PORTABLE_MATCH_RNG_V3_20261225.json
node tools/gen2_perf_lab/cli.mjs rng docs/testing/GEN2_PORTABLE_MATCH_RNG_V3_PAIRED_20261225.json
node tools/gen2_perf_lab/cli.mjs cup docs/testing/GEN2_RNG_V3_LOCAL_20261225.json
```

[The old runner](../rng_v3/benchmark.py) times the real match path with directly
injected factories. Its native module is the standalone experiment. The legacy
and v3 draws led to 353 and 315 rallies respectively. The reader withholds all
main paired deltas in this case. The optional one-match word implementation
control is separate. The previous-v3 and candidate-v3 file has a common full
match digest and 315 rallies on both backends. Within each backend, align the
two arrays by repetition, infer A-first for even indices and B-first for odd
indices from the runner, and compute the median of 100 × (B−A)/A elapsed time.
Backend runs are sequential and do not form Python vs C++ pairs. Recorded
median rates are checked for consistency with the raw durations.

Historical Windows AMD64, Python 3.12.10, word acceleration enabled. Six pairs
per row. Negative values mean less elapsed time. Each match sample covers five
BO5 fixtures and one BO3 fixture including snapshot and result dump.

| Archive metric | Paired median | A first | B first | B lower |
| --- | ---: | ---: | ---: | ---: |
| Python derive | −14.72% | −15.34% | −13.67% | 6/6 |
| Native derive | −48.74% | −47.88% | −49.60% | 6/6 |
| Native integer | +0.43% | +0.92% | −0.84% | 2/6 |
| Native segment batch | −0.23% | −0.01% | −0.45% | 4/6 |
| Python matches | −2.29% | −2.75% | −1.83% | 4/6 |
| Native matches | −3.52% | −2.20% | −4.83% | 5/6 |

Native match pairs range from −30.77% to +7.12%. The range of medians after
dropping any single pair is −4.83% to −2.20%. This measures sensitivity only.
Order is confounded with repetition and microbenchmark seed parity. No confidence
interval, gating threshold or attribution of match savings to derive follows.
The archived reports omit source revisions. No performance number here is a new
measurement of 0320f712. Prioritize direct match attribution over another derive
rewrite.

### Short dispatch probe pending Python execution

Use the verified production build in a fresh disposable lab checkout. Set D to
a new private output directory. Capture git HEAD, clean status, build record,
interpreter and host details with the raw report. Use assertions enabled.

```sh
export PYTHONPATH="$PWD/src:$PWD" PYTHONHASHSEED=0
python tools/build_gen2_canonical.py --check
python -m pytest -q tests/experiment_gen2/test_perf_lab_dispatch.py
python -m tools.gen2_perf_lab.match_dispatch > "$D/dispatch.json"
node tools/gen2_perf_lab/cli.mjs rng "$D/dispatch.json"
```

Stop on any error. The probe selects the sport-rng.v3 stream with root 803 and
candidate arithmetic in both arms. Both use Python sport arithmetic and rounding.
A uses PortableRngV3 with the recorded word acceleration setting, B uses the
verified production extension. The untimed verify pass observes all six fixture
seeds at MatchEngine dispatch, checks their branches and runs both generators.
Each backend gets a warmup. Six alternating pairs follow in the same interpreter.
The timer covers the six production_match calls. It excludes scope setup and
verification. Every pass checks the digest over complete results and nonempty
rally, timeline and stamina evidence for each match. The output holds one
common witness. The offline reader cannot re-authenticate absent raw events.
This isolates the match RNG switch. It excludes the slot runtime, storage,
worker scheduling and independent Replay. The old injected digest is inapplicable.

### Cup cross-check

[career_trial](../rng_v3/career_trial.py) creates three matches and three
separate processes for creation, cold open plus play, and audit. The short form
has eight saves, five weekly steps and 15 Replay steps. The reader also accepts
existing W52 and W61 season evidence, isolated by width and horizon. It checks
the pinned COHORT_SPORT projection and equal final player digests. The projection
omits owner-specific hash links. Audit belongs to the producing runner. File
size is the main SQLite file at audit time. Peak RSS is cumulative within each
stage process. Phase times exclude gaps and cannot be summed into end-to-end
latency. Worker children are absent from reported CPU and peak RSS.

With a verified build and a new D, a focused short control for later execution
is below. Omit the season flag. Run one comparison at a time.

```sh
set -e
python -c 'import sys; sys.exit(int(not __debug__))'
for mode in python native native python; do
  python -m tools.rng_v3.career_trial --width 61 --mode "$mode"
done > "$D/cup.jsonl"
node tools/gen2_perf_lab/cli.mjs cup "$D/cup.jsonl"
```

Python vs native toggles multiple features including RNG, math and canonical
writing. For worker verification overhead use native workers workers native.
Workers run in verify mode. Child readiness waits occur outside slot timing.
Keep both paired wall changes and the raw CPU, RSS and byte counts. A single
pair or the historical archive yields absolute observations only. In the archived
W61 native and worker-verify cases the two-slot totals were 0.3692 and 0.6214 s,
with equal sporting and player witnesses and 5,718,016 bytes each. One sample
with verification cannot decide production parallelism. No long run is authorized.


## Block 4 · one logit per controlled rally · unmeasured

The [patch](rally_logit.patch) stays outside src. Apply only to a disposable
lab twin. It reuses the already clamped logit for the opening, every segment
and both possible terminal paths. Only a rally reaching the loop computes
the division by 3.5. All subsequent arithmetic retains its original order.
The optional helper arguments preserve independent callers and handle a valid
zero using an explicit None check. No value survives the rally. The same
probability on another rally may execute under a different math policy.

For R controlled rallies and S total segments the current code calls
`_probability_logit` once at opening, S times across all loops and once at
termination per rally, for 2R + S calls. The trial uses R. The count excludes
any historical rallies without a control trace. The offline audit reader refuses
partial coverage. The legacy fixture checks exercise the counting logic only.

```sh
node tools/gen2_perf_lab/rally_test.mjs
node tools/gen2_perf_lab/cli.mjs rally docs/rally_diagnostics_v2_600.json
```

Projecting these call sites on the [historical V2 audit](../../docs/RALLY_DIAGNOSTICS_V2.md)
from a1a8b9b gives 37,700 rallies, 2,767 opening closures and 181,563 segments
across six cohorts of 100 matches. That projects to 256,963 vs 37,700 logit
calls, 219,263 fewer (85.33%). Two independent small archived fixtures contain
12 traces and 69 segments, yielding 93 vs 12 calls. Do not combine the corpora.
These counts carry no timing claim. Python v3 already caches 1,024 logarithms.
The change adds keyword passing and conditional checks. It may lose on time.

### Short paired experiment

Run from the clean isolated lab branch with the repository dependencies,
Python 3.12 and Node 20. Both worktrees use exactly the same lab HEAD, whose
src tree must equal 0320f712. The second gets only the patch. The driver
checks the imported engine path and both Git blob IDs. Use a fresh private
directory and leave failed evidence for diagnosis. No CI or season simulation.

```bash
set -euo pipefail
A=$(git rev-parse --show-toplevel)
D=$(mktemp -d)
B="$D/candidate"
git worktree add --detach "$B" HEAD
git -C "$B" apply --check tools/gen2_perf_lab/rally_logit.patch
git -C "$B" apply tools/gen2_perf_lab/rally_logit.patch
for tree in "$A" "$B"; do
  (cd "$tree"
   export PYTHONPATH="$tree/src:$tree" PYTHONHASHSEED=0
   python -m pytest -q -o addopts= tests/experiment_gen2/test_perf_lab_rally.py \
     tests/domain/test_rally_control.py::test_segment_24_is_a_contextual_forced_terminal \
     tests/domain/test_rally_control.py::test_control_trace_tampering_is_rejected_before_replay
   python -m pytest -q -o addopts= tests/domain/test_match_engine_performance_equivalence.py -k byte_identical)
done
run_rally_block() {
  local name=$1 leg tree
  shift
  mkdir "$D/$name"
  for leg in A1 B1 B2 A2; do
    tree=$A
    if [[ $leg == B* ]]; then tree=$B; fi
    (cd "$tree"
     PYTHONPATH="$tree/src:$tree" PYTHONHASHSEED=0 \
       python -m tools.gen2_perf_lab.rally_trial "$leg" "$@") > "$D/$name/$leg.json"
  done
  node "$A/tools/gen2_perf_lab/cli.mjs" rally "$D/$name"/{A1,B1,B2,A2}.json
}
run_rally_block python
```

For a separate native block first verify the identical trusted production build
in both disposable trees with `python tools/build_gen2_canonical.py --check`.
The build must support accelerated sport arithmetic and v3 RNG. In the same
shell use `run_rally_block native --native`. A missing accelerator fails the
trial. An individual operation may still fall back to Python.

Each leg checks the six-fixture v3 corpus. An instrumented warmup compares
the ordered logit arguments to all traced probabilities and counts hits and
misses in numerics_v3.log inside those calls only. Native calls bypassing this
cache are absent from both counters. A clean discarded pass warms the restored
method. Three clean samples then time snapshot, simulation and complete result
dump. Every repetition must exactly match the complete warmup digest and log
counts. The comparator requires agreement across all legs, including binary
identity where applicable, and reports both paired wall and CPU changes from
leg medians alongside within-leg ranges and between-leg spreads.

Keep raw reports. If effects reverse with order or overlap run variation, treat
them as unresolved. Recheck a reproducible gain on real slots with independent
Replay before any integration. A reduction in call count alone cannot qualify.
No new match timing or acceptance decision is recorded here.


## Block 5 · who serializes the history?

Recompute the archived breakdown from the lab root. These commands read
existing JSON only. No career generation or network access.

```sh
R=docs/testing/results/gen2_recovery_2348.json
H=docs/testing/results/gen2_admin_2350.json
node tools/gen2_perf_lab/test.mjs
node tools/gen2_perf_lab/cli.mjs encoding "$R"
node tools/gen2_perf_lab/cli.mjs encoding "$R" "$H"
```

[Recovery #2348](../../docs/testing/GEN2_RECOVERY_2348.md) has profiles at
three comparable W11 depths for the same synthetic 72-player W52 Run.
These are the final B arm, fef139a5. The W61 control and the timing-only
ordinal 114 are excluded. The ordinal 10 profile ran an additional Replay
before Restore, so this comparison stops at the preceding history audit.
Each row describes only the first direct Admin inspection after startup.

| Ordinal | Closed checkpoint events | _decode_event calls | model_validate_json | model_dump | SQLite body bytes | L5 logical read bytes | Writer bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 22 | 22 | 74 | 7,356 | 3,190,929 | 25,612,304 | 26,616,292 |
| 62 | 87 | 87 | 230 | 14,653 | 10,165,815 | 73,900,717 | 52,868,868 |
| 166 | 217 | 217 | 542 | 29,933 | 24,396,967 | 172,365,855 | 108,628,405 |

The number of decodes tracked the number of closed events exactly. This is
consistent with traversal of closed history. Counts alone cannot identify
which events were decoded or whether any were repeated. cProfile times
include child calls and profiler overhead. Never sum them or use them as
clean wall times. SQLite body bytes count returned BLOBs including rereads.
Neither that count nor writer traffic measures physical disk I/O.

The [#2350 data](../../docs/testing/results/gen2_admin_2350.json) use the
same ordinal 166 inputs and the same A source tree as #2348 final B. Keep
the HTTP timings separate. The second command checks the input digests
and joins each arm's cProfile counters with its own clean measurements.
The two archives retain shared witnesses per case, so this cannot repeat
the original per-leg validation.

| HTTP first response | Mean A s | Mean B s | A writer bytes | B writer bytes | Logical bytes read in either arm |
|---|---:|---:|---:|---:|---:|
| 72 players | 16.261 | 11.908 | 108,628,405 | 143,071,776 | 172,365,855 |
| 160 players | 17.810 | 12.044 | 116,081,108 | 153,330,215 | 294,338,801 |

Both B pairs were faster even though the writer reported more bytes.
The writer can cover a different share of work in each build. Reject a
byte-only regression gate. These historical comparisons do not predict
performance of 0320f712 or the current on-demand history path.

### Short live control pending Python execution

Use the W11 fixture, verified build, environment and probe function above.
Keep one worker, the same source, and the same history mode across the
three processes. Capture host and build metadata separately. Use fresh
output names. No Replay, season or real save is needed.

```sh
set -e
for mode in time profile encoding; do
  probe "$A" --mode "$mode" > "$D/recovery-$mode.json"
done
node tools/gen2_perf_lab/cli.mjs encoding "$D/recovery-time.json" \
  "$D/recovery-profile.json" "$D/recovery-encoding.json"
```

Only time supplies wall measurements. The reader rejects differing saved
identities, phases, writer context, binary hash or logical traffic. Diagnose
unexpected variation before comparing runs. The counter for persistence
is already inside Restore. Profiled functions are reported by call site.
Missing functions mean unavailable evidence. The report does not infer a
zero time. cProfile observes its own thread.

Encoding is a separate instrumented process. It wraps the original event
hash functions and LocalWriter methods for each measured phase, leaving
all original checks active. A per-kind LRU of 4,096 completed digest strings
records the previous measured phase. Hits indicate repeated digest values
within the phase or across phases. Eviction makes this a lower bound. Equal
digests do not authorize bypassing validation or reusing mutable objects.
The observer stores neither event objects nor payloads, and exports counts
only. LocalWriter attempts include model refusals that generic fallback
statistics miss. A refusal may lead to another writer call. Do not add the
two attempt counts to estimate unique records. These hooks see process
threads and stores, excluding child processes. They distort CPU and RSS.

### Match profiler controls

The benchmark now releases previous outputs after fingerprinting and uses
the portable peak RSS helper. The Unix sampler checks fingerprints and
engine call counts across warmup, CPU and optional heap runs. It reports
empty passes as errors, includes heap-only and GC-only phases, and releases
its signal handler, timer and callback even on exceptions. Use a fresh
process. Disable other profilers. The standalone process writer is chosen
by SQUASH_COMPILED_CANONICAL independently of the Gen II step writer.
The process writer is reported after warmup. Labels describe Python stack
boundaries. They cannot resolve CPU inside a native function. Sampling
includes benchmark fingerprinting, which has its own phase and is excluded
from the benchmark's inner wall timer. Prior phase labels are not comparable.

## Block 6 · memory after closing a career

Run the offline checks and inspect the older #2348 archive from the repository root.

```sh
node tools/gen2_perf_lab/memory_test.mjs
node tools/gen2_perf_lab/cli.mjs memory docs/testing/results/gen2_recovery_2348.json
```

Historical final build `fef139a58e0b465b76a5b03f97e88ba1737f4462`. Each endpoint
uses the mean of clean B1 and B2. Peak covers the entire recovery worker.
RSS after Restore is sampled before releasing that runtime. Units are MiB.

| Calendar | Players | Ordinals | Closed events | Window events | Input | Peak | RSS after Restore |
|---|---:|---|---|---|---|---|---|
| W52 | 72 | 10 → 166 | 22 → 217 | 1 → 1 | 3.85 → 32.47 | 237.1 → 242.1 | 213.0 → 231.7 |
| W52 | 160 | 10 → 166 | 22 → 217 | 1 → 1 | 5.59 → 53.79 | 258.1 → 267.8 | 227.2 → 252.3 |
| W61 | 72 | 22 → 42 | 7 → 7 | 31 → 71 | 6.01 → 12.89 | 666.2 → 1372.3 | 579.0 → 1184.7 |

Stratify by window and calendar before using career age. Match volume, event
composition and calendar differ. These observations cannot establish causation
or a leak. Separate allocation diagnostics cover two inputs only. Their live
bytes count traced allocations remaining at the end of one phase, before GC.
No timing or memory target for the current candidate follows from this archive.

### Short post-close experiment pending execution

From the lab checkout with the Linux environment and native build above, use
fresh CPython 3.12 processes. Keep `--first-slot` on the generator. The default
generator is long. This option stops after saving the first slot with a played
match, excludes walkovers and checks rally, timeline and stamina counts and
ownership. It fails if no such slot occurs before W11. Only generated offline
copies belong here.

```sh
set -e
D=$(mktemp -d)
python tools/build_gen2_canonical.py --check
python -m pytest -q -o addopts= tests/experiment_gen2/test_perf_lab_retention.py
python -m tools.make_gen2_recovery_depth "$D/slot" --players 72 --first-slot
for mode in retention-rss retention
do
    python -m tools.bench_gen2_recovery "$D/slot/first-slot.sqlite" --mode "$mode" > "$D/$mode.json"
    python -m tools.bench_gen2_recovery "$D/slot/first-slot.sqlite" --mode "$mode" --release-links > "$D/$mode-release.json"
done
node tools/gen2_perf_lab/cli.mjs memory "$D/retention-rss.json" "$D/retention.json" \
    "$D/retention-rss-release.json" "$D/retention-release.json"
```

Each worker opens the same Saved head three times on a private copy. The first
two reports alone suffice for the normal case. In the other workers the probe
clears `cp_hash` and `receipt_ids` only after closing the disposable runtime.
These hold a bound method and a runtime reference. Historical readers already
clear both links. This test cannot establish that clearing them is safe for
every owner or for a borrowed heap.

* Compare RSS in KiB from the untraced worker with Python allocation trends
  in bytes from the traced worker. Keep the tracer's own memory separate.
  The observer retains small weakref tuples. Cycle one includes warmup.
* Check `observer` before interpreting a missing log. The probe samples one
  in-memory match and the last event without requesting historical detail.
  Absent and unsupported objects supply no lifetime evidence.
* Weakrefs are checked after leaving both contexts with automatic GC paused,
  after explicit collection and at the end of the three cycles. A runtime
  alive only at close suggests delayed collection. A survivor after GC
  warrants an ownership audit. RSS alone cannot identify the retained graph.
* Reject drift in source, binary, head, fingerprints, windows, settings and
  coverage. Require a clean worker with GC enabled, no existing trace or
  frozen heap, and no remaining frozen objects after collection. Inspect
  cycle 3 minus 2 as a diagnostic only. Repeat independently before drawing
  conclusions about steady state. This does not exercise continuous play.

## Block 7 · repeated opens and active slot history

### Where the historical RSS rose

Join [#2345](../../docs/testing/results/gen2_entry_draw_2345.json) and
[#2348](../../docs/testing/results/gen2_recovery_2348.json) on the input file
digest. Check the run, branch, Saved revision and root, ordinal, players and
closed event count. Two W61 snapshots qualify, both with 72 players, 11 editions
and seven closed events. Compare within each column only. The historic B builds
and processes differ. Each value is the mean of the first two clean B legs,
excluding the extra BAAB repetition at ordinal 22.

```sh
node tools/gen2_perf_lab/window_test.mjs
node tools/gen2_perf_lab/cli.mjs window docs/testing/results/gen2_entry_draw_2345.json \
  docs/testing/results/gen2_recovery_2348.json
```

All memory figures below are MiB. Entry measures the running process peak
through the Draw including startup. Recovery reports instantaneous RSS after
startup, before and after the second open of the **same** head, and after
Restore. The last column is the cumulative process peak through Restore.

| Ordinal | Active events | Prior slots | Entry peak | Fresh | Before second open | After second open | After Restore | Peak through Restore |
|---|---|---|---|---|---|---|---|---|
| 22 | 31 | 16 | 286.6 | 293.5 | 292.6 | 445.6 | 579.0 | 666.2 |
| 42 | 71 | 36 | 463.4 | 470.4 | 483.5 | 797.3 | 1184.7 | 1372.3 |

The second open alone added 153.1 and 313.8 MiB respectively, computed from
unrounded pairs. The recovery process closed Admin and requested collection
before this open. RSS cannot distinguish live graphs, native memory or allocator
reuse. A standalone Restore experiment would need a separate process. In the
entry worker the two decisions and Draw read 8, 0 and 22 L5 blobs in both
windows. Draw read volume rose from 1,456,168 to 2,347,394 logical bytes.
Application counts also changed. These rows do not isolate an event cost.

### Two small controls pending execution

Use the lab checkout and the serial Linux environment in Block 1. Reuse
the generated Block 6 fixture or generate it once as below. The controls make
private copies. No long generation, real saves or external processes are needed
beyond these commands.

```sh
set -e
D=$(mktemp -d)
python tools/build_gen2_canonical.py --check
python -m pytest -q -o addopts= tests/experiment_gen2/test_perf_lab_window.py \
    tests/experiment_gen2/test_perf_lab_retention.py tests/experiment_gen2/test_perf_lab_overview.py
python -m tools.make_gen2_recovery_depth "$D/slot" --players 72 --first-slot
F="$D/slot/first-slot.sqlite"
python -m tools.bench_gen2_recovery "$F" --mode handoff > "$D/handoff.json"
python -m tools.gen2_perf_lab.window "$F" > "$D/control.json"
python -m tools.gen2_perf_lab.window "$F" --observe > "$D/observed.json"
node tools/gen2_perf_lab/cli.mjs window "$D/control.json" "$D/observed.json"
```

The handoff worker stops after Admin inspection and a second verified open.
Read `admin.open`, `closed`, `after_gc` and `same_head_open` in order. All
weakrefs belong to the first runtime. Automatic GC remains enabled, so
`closed` may already reflect collection. An alive runtime after explicit GC
merits inspection of its owners. If it is gone, inspect the sampled payloads
and allocator separately. The source digest and complete Saved identity must
survive. This worker never restores or advances the career.

The other workers start at the first saved W9 slot, finish the synthetic W9
and W10 schedule with Save after every command, and stop at W11. Each checks
the final head again on reopen. The analyzer compares every command, revision
root, checkpoint and tour fingerprint, interpreter, native binary and recorded
settings. It rejects missing slot coverage and changing observer lifetimes
that would resurrect a weakref. These are parity and diagnostic runs only.

* The observer intercepts the base `week_events` and `played_continuations`
  getters and three imported `group_resolved_matches` functions during Preview,
  Execute and Save. It excludes slot inspection, the L5 tuple wrapper, explicit
  count-only access and uninstrumented callers. Counts describe returned
  references or dictionary entries. They cannot establish payload copying.
  Inclusive nanoseconds overlap. Preserve duplicate and conflict checks.
* The absolute event index combines the initial closed base and local index.
  Only a closed base beyond that index counts as retirement. Check the first
  match, result and all three log weakrefs after Save and the next step.
  Before Save the old Saved checkpoint may legitimately hold them. A null
  retirement result means the window never passed the sample.
* No forced GC or additional match references cross a step in the observer.
  Memo bytes cover only encoded bytes of `result_match_json`. The W9 canonical
  result may never exercise that legacy memo. There is no evidence about cache
  eviction when it is absent. The Python tests use small graphs and SQLite
  fixtures. They do not execute the career.

## Block 8 · Entry decisions and Draws

### Where the old FAX timings changed

```sh
node tools/gen2_perf_lab/entry_test.mjs
node tools/gen2_perf_lab/cli.mjs entry docs/testing/results/gen2_entry_draw_2345.json
```

[Archive #2345](../../docs/testing/GEN2_ENTRY_DRAW_2345.md) compares `baaec90d`
and `0afaadc5`. The table splits the old 1,040-player S1 W02 result into
phases using both clean ABBA pairs. Each window contains one decision with
11,966 applications and four Draws. Seconds per window, means of two runs.
Wall includes command setup outside the three phase timers.

| Operation | A | B | B minus A |
|---|---:|---:|---:|
| Decision wall | 4.917 | 4.932 | +0.014 |
| Decision Save | 0.093 | 0.245 | +0.152 |
| Draw wall | 12.751 | 11.393 | −1.358 |
| Draw Preview | 6.317 | 6.002 | −0.315 |
| Draw Execute | 6.396 | 5.327 | −1.069 |
| Draw Save | 0.036 | 0.038 | +0.001 |

Both Draw Execute pairs fell. Decision Save rose in both pairs, even though
the L5 counter recorded 1,028,073 new blob body bytes in each decision.
The four Draws read 209,647,000 → 171,536,872 logical bytes and inserted
97,504 body bytes in either arm. Native writer output in B was 100,179,896
bytes across 32 calls. Missing A writer counters remain unavailable. Encoding
volume, logical reads and compressed inserts measure different work. None
measures physical disk transfers or a compression ratio.

In the separate Draw profiles, history_receipt calls fell from 48 to 40.
Both versions still invoked to_submission_batch 24 times and _build_field
eight times. At all three 72-player depths, both decisions within a window
had identical ordered application digests. The receipts remain distinct.
The 22nd ordinal changed direction in the independent BAAB repeat, +8.25%
then −13.31%. The analyzer keeps the series separate. Archived identities
are shared summaries, so individual historical legs cannot be reauthenticated.

### Current fast profile · pending execution

Current `fast` already enables both guarded optimizations. EntryEvidence
rechecks source and retained content on hits. Prepared application reuse can
skip the second application after Preview when its checks pass. Neither
removes the need to validate an accepted Tour. The old profile counts cannot
be assigned to this build. The experiment isolates both options while holding
the remaining profile constant.

Use a clean Linux shell, the same checkout, the serial Block 1 environment
and a verified native build. No changes to the Saved format. The generator
uses the existing v1 default. Its original CLI default reaches
ordinal 42, so keep the explicit short limit below.

```bash
set -euo pipefail
D=$(mktemp -d)
export PYTHONPATH="$PWD/src:$PWD" PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0
export SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_SLOT_WORKERS=1 SQUASH_GEN2_MATCH_WORKERS=0
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MAX_READERS=1
python tools/build_gen2_canonical.py --check
python -m pytest -q -o addopts= tests/experiment_gen2/test_perf_lab_entry.py \
    tests/experiment_gen2/test_gen2_entry_evidence_reuse.py tests/experiment_gen2/test_entry_draw_snapshot.py
python -m tools.make_gen2_entry_depth "$D/v1" --through 6

entry_matrix() {
    local root=$1 ordinal=$2 draws=$3 out arm evidence prepared
    local -a reports=() extra=()
    out=$(mktemp -d "$D/matrix.XXXXXX")
    for arm in 00 10 11 01 01 11 10 00 00 10 11 01 vv
    do
        if (( ${#reports[@]} >= 8 )); then extra=(--profile); fi
        evidence=${arm:0:1}
        prepared=${arm:1:1}
        if [[ $arm == vv ]]; then evidence=verify; prepared=verify; fi
        local path="$out/${#reports[@]}-$arm.json"
        SQUASH_GEN2_ENTRY_EVIDENCE_REUSE="$evidence" \
        SQUASH_GEN2_PREPARED_APPLICATION_REUSE="$prepared" \
        python -m tools.bench_gen2_entry_draw "$root/$ordinal.sqlite" "$ordinal" 2 "$draws" \
            "${extra[@]}" > "$path" || return 1
        reports+=("$path")
    done
    node tools/gen2_perf_lab/cli.mjs entry "${reports[@]}" > "$out/summary.json"
    echo "$out/summary.json"
}
entry_matrix "$D/v1" 6 1
```

The first eight workers run in forward and reverse order. Run each in a
fresh process, with matching environment, database and native binary.
The first bit selects evidence reuse and the second selects prepared
application reuse. `00` still uses all other fast options. The analyzer accepts
the first eight reports alone or the complete thirteen. It checks ordered
decisions, fields, Draws, schedule, receipt digests and every intermediate
Saved root. Every worker also verifies its own reopened results.

Only the five extra workers trace SQL and Python calls. Inspect `coverage`
for hit/miss counts and accepted/fallback handoffs. Zero coverage is
inconclusive. In `vv` both mechanisms also recompute reused results. Never
include those profiles in timing. The profiles cover commands, excluding
pending-command selection, startup, private copy and reopen. Peak RSS
includes startup. Function times overlap.

For the next short closure control, use new disposable directories and the
existing experimental selector only on creation. Keep each matrix separate.

```bash
python -m tools.make_gen2_entry_depth "$D/short-v1" --through 10
python -m tools.make_gen2_entry_depth "$D/short-v2" --through 10 --experimental-entry-result entry_portfolio_result.v2
```

Use `entry_matrix "$D/short-v2" 7 0` for two decisions just after the W7
Draw, and `entry_matrix "$D/short-v2" 10 1` for W11. The same calls apply
to short-v1. The v2 closed row count is a per-decision delta. A W8 closure
can yield zero newly closed rows in W11. Different formats have different
identities. Comparing their timings cannot demonstrate cross-format parity.
No season extrapolation from these small controls.

Before attempting a sort optimization, inspect resolve_entry_portfolio and
check_keys in the profiles and compare changed rows with carried rows.
The current resolver sorts the same final application keys separately for
applications and changed. A single shared ordering is a trial only if measured
cost warrants it. Preserve locks, withdrawals, priority ranges and all proofs.
