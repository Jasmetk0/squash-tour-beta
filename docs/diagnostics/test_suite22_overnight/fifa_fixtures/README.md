# FIFA research reports in critical tests

These seven modules validate research, provenance and calibration. They exercise the
checked-in FIFA datasets and the real report builders. The results carry no permission
to author player ratings or to promote a model. These cases cover shared product data.
They do not exercise Saved storage, a live Gen II L5 run or a migration.

[Hosted comparison](HOSTED.md) covers the test change in Fast CI 49429857718.
The later diagnostics revision adds one independent critical integrity test.
It leaves the seven modules and the two fixture controls unchanged.

## What changes

The control is `642e209574408af660c8c44713e6e6133812aad9`. The test change is
`4f3cdc29642c312c64b47eb37a04880184b11782`. It changes only the seven test modules below
and adds `tests/support/fifa_reports.py` and `tests/application/test_fifa_report_fixtures.py`.
The original modules, tests, markers and assertions stay independently addressable.
Each module obtains its own report from the same zero-argument builder, once for its
dependent tests. Selecting just one consumer still invokes that real builder. A module
with no selected consumer does no shared preparation.

| Module under `tests/application/test_fifa_*.py` | Tests | Calls before → after | Mean pytest s A → B | What would be lost if the checks were removed |
|---|---:|---:|---:|---|
| `2023_ranking_outcome_validation` | 6 | 2 → 1 | 144.44 → 90.71 | Ranking dataset registration, reviewed values, population of the evidence index, review and held-out splits, no provenance leakage |
| `dimension_score_prototype_audit` | 5 | 5 → 1 | 135.57 → 27.89 | Prototype samples, exact flags, source identities, missing countries and no authoring |
| `structural_feature_hypotheses` | 5 | 5 → 1 | 131.81 → 24.67 | Rejected simple hypotheses, exclusion of held-out observations and interpretation limits |
| `prototype_signal_audit` | 4 | 4 → 1 | 108.60 → 27.58 | Measurement versus rating, source gaps, diagnostic inversions and no authoring |
| `country_calibration_signals` | 5 | 5 → 1 | 136.65 → 26.89 | Coverage, normalized source facts, aggregate boundaries, missingness and signal-specific percentiles |
| `dimension_evidence_scores` | 7 | 4 → 2 | 129.44 → 83.04 | Curve, recipe intersections, country ordering, scale weights and missing scores |
| `observation_identity_resolutions` | 4 | 3 → 1 | 47.19 → 16.29 | Provenance, exact coverage, semantic fingerprints, page-aware mapping and invalid-shape rejection |

The local pytest means compare the control A with the fixture change B, including
setup, call and teardown across each module. The call counts refer to the specific top-level builder in each module. In particular,
`test_recipe_coverage_matches_required_signal_intersections` still calls `build_signals()`
and `build_dimension_evidence_scores()` independently and in the original order. The
identity test still reconstructs a validated Pydantic model for its hashing check.
Nine tests retain their entire original functions. Twenty-seven obtain a private
copy. No module borrows another module’s report.

The 27 Python signatures now accept the fixture. The pytest node IDs remain
stable. [A literal reference search](callers.json) used `git grep -n -w -F`
for all 27 names and seven module names at both pins. It found only the
original function declarations and six legacy module weights in
`tools/run_pr_critical_shard.py` in the checked code and workflow files.
It cannot rule out dynamically assembled names or callers outside the repository.
Invoke these cases through pytest.

## Isolation and limits

A function-scoped fixture receives a deep copy via a private module fixture. This
retains validated Python model types and the aliasing inside the country/signal
views. JSON is used only for SHA-256 fingerprints of complete reports. The encoding
preserves key order, disallows non-finite numbers, distinguishes booleans from integers
and serializes Pydantic data in JSON mode. A fingerprint mismatch fails the
copy before any test assertions or fails teardown if the source changed.
Object identity, Python types and private model fields require the separate
graph checks below. Each process and module creates a fresh generator. It has no global cache, on-disk fixture or SQLite state.

The optimization assumes these exact builders are deterministic over a fixed checkout
and these tests read the same inputs. Fewer incidental evaluations give fewer
opportunities to observe a failure that occurs only on a particular invocation.
No original test compared independent evaluations of the shared builder. Tests that
change an input, call order, validation mode or policy, or that require repeated
evaluation, must invoke the builder themselves. Revert the test change if that
assumption ceases to hold. The standalone builders, calibration export context,
selection rules, release gate and production code are unchanged.

## Evidence

[Recorded measurements](measurements.json) include both pins, the exact 36 original
node IDs, per-node timings in list order, all seven report fingerprints and the direct
call counts. For each original node, `direct_calls_in_test_bodies` records
the static call sites before and after the edit. The measured fixture setup
events identify which consumer first triggered each shared build, in both
normal and reverse order. Adding that one invocation to the remaining direct
calls gives `builder_calls_by_node_in_list_order`. Those arrays always follow
the top-level node list, including for the reverse run. Separate instrumented
runs verify the per-module totals and output hashes.

[proof.py](proof.py) restores only the known fixture bindings in memory
and requires the full function syntax trees to match, including all 246 assertion statements,
loops, conditions and exception checks. It also checks the remaining imports, markers
and module declarations in order. Counts describe source statements. The behavioral
controls below exercise real failures.

For all six captures the comparison requires the selected nodes to match the
source, reversing only the separate candidate evidence pass. Raw telemetry must
account for every successful setup, call and teardown in order, and reproduce
the per-node, phase and fixture totals. Replaying all six original captures with
these checks reproduced [measurements.json](measurements.json) byte for byte
(SHA-256 `157a5f540b62091273881a489a5fc5b43037c7ea245c8d1d87a63750baa5b5ed`).
This replay checks the original observations and adds no timed run.

A denotes the control and B the test change. Each row is a fresh single-CPU process
with the same 36 original cases, checkout-specific imports and the locked dependencies.
Wall time brackets the telemetry invocation. The pytest column sums setup, call
and teardown. CPU is process time. Peak RSS is Linux `VmHWM`. The two I/O columns
come from `read_bytes` and `write_bytes` in `/proc/self/io`. A cache hit can make
the first value zero even when the process reads a large input.

| Run | Wall s | CPU s | Pytest phases s | Peak RSS KiB | Read bytes | Written bytes |
|---|---:|---:|---:|---:|---:|---:|
| A1 | 835.546 | 675.968 | 834.510 | 683,916 | 16,478,208 | 1,101,824 |
| B1 | 294.497 | 235.053 | 293.289 | 686,484 | 76,374,016 | 2,547,712 |
| B2 | 301.889 | 238.501 | 300.846 | 685,664 | 0 | 106,496 |
| A2 | 833.947 | 669.298 | 832.885 | 683,716 | 2,490,368 | 188,416 |

The control averaged **834.747 s** elapsed and the candidate **298.193 s**.
The difference is **536.554 s (64.28%)** across the seven modules,
equivalent to 8.943 minutes of elapsed time in this local serial invocation.
Mean CPU fell from 672.633 to 236.777 seconds (64.80%).
Mean peak RSS changed from 683,816 to 686,074 KiB.
The 27 function-scoped copies and their checks took 0.561 and 0.497
seconds in aggregate setup time. The machine was shared. These two pairs describe
local observations, with no prediction of GitHub queue time, billed minutes,
whole-workflow wall time or distribution across other runners.

The two separate evidence runs executed the same original cases, with the candidate
in **reverse execution order**. Exactly 28 and 8 direct calls respectively returned
matching SHA-256 fingerprints for each of the seven reports. They are excluded
from the table because fingerprinting every builder return would charge the
control more times.

[Historical Fast CI](actions.json) gives the GitHub merge checkouts and pytest phase
times for [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552),
[49399212682](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399212682)
and [49401722908](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49401722908).
Those runs spent 515.67, 503.78 and 495.56 seconds on these 36 cases. Subsequent
consumers accounted for 336.79, 324.50 and 323.89 seconds, including their assertions.
These are historical costs. Every assertion still runs and every copy costs time.
All three historical checkouts placed these modules in zero-based partitions
3, 6, 9, 10, 11 and 12. The largest sum of module phase durations occurred
in partition 11, 1 and 3 respectively. Partition 1 runs the long FIFA Earth
fork and gains nothing directly from these fixtures. No critical-path
or billing estimate follows from summing all module costs.

### Fault and isolation results

[controls.json](controls.json) records the affected node IDs, expected exits,
failure messages, injected-file hashes and separate positive results.

- Explicit collection with `-m pr_critical` on these modules selected the same 36
  original cases in order. Including the two new guard tests raised the candidate
  total to 38. Those two passed in 0.202 seconds of pytest time.
- Both original and candidate tests rejected an added held-out ranking observation
  in model provenance. Only the dedicated provenance test failed. The adjacent
  split and threshold checks still passed.
- A consumer on each version changed the Czech participation signal and failed
  intentionally. The following test still saw the original value. Interrupting
  candidate preparation returned pytest exit 2. Two fresh, concurrent pytest
  processes retried successfully after rollback on the same disposable export.
- All 27 candidate consumers passed individually in separate processes. The two
  new guard tests exercise failed consumers, concurrent copies, deliberate corruption of a copy and mutation of the source.
- In an isolated candidate export, the offline comparison rejected a hidden
  test, a deleted assertion with an unchanged test count, a wrong builder and
  a change from the critical marker to smoke. This comparison is an audit
  tool, independent of automatic CI selection.

An [independent review](review-graph.jsonl) checked two actual copies per builder,
including Pydantic field sets and private fields. The seven sources contained
18,856 distinct mutable objects in aggregate. The two copies shared zero mutable
objects with each other or with the source in every module. All 1,750 internal
aliases were preserved, including the signal rows referenced from both the
country and measurement views. A separate run of [graph.py](graph.py) reproduced
the type, value and alias fingerprints.

[The tracked file comparison](measurements.json) checked all paths in both Git
trees, including the executable bit and object type. Apart from seven changed
test files and two additions, the remaining 16,990 paths match, including
656 source files, 106 scripts and 13,787 configuration
entries. The full Git tree identities are recorded for `src`, `scripts` and
`config`.

[Configuration reads](configuration.json) cover only the seven direct builder calls
in that second graph run. A Python audit hook observed 11,831 opens of
1,847 distinct files in the 2023 ranking builder alone, including
`config/world_packages/real_world` and the Earth research data. The counts
include repeated reads within nested helpers. No write opens under `config`
were observed in the seven calls. Each group digest covers sorted relative file
names, SHA-256 of their contents and open counts. A second digest excludes
open counts to compare the actual file sets and content. The seven calls had
four distinct input sets by that measure. The observer checked every
opened configuration file against its tracked Git blob. Even builders with
matching file sets keep their own preparation and assertions.
The record excludes test assertions, module-import setup and data accessed outside
`config`. It supports the fixture boundary review. Using it to omit CI checks
would miss other dependencies.

Ruff 0.16.10 found no new diagnostics with rules
`C901,PLR0912,PLR0915,E4,E7,E9,F,I,UP,B,C4,SIM` and maximum McCabe complexity 8.
The existing C408 warning in the untouched invalid-resolution test remains. This change carries no
internal-release or merge approval.

## Reproduce

Use two clean checkouts and the hash-locked Fast CI Python environment. Run the scripts
from this directory by absolute path with the working directory set to the checkout
under measurement. Set `PYTHONPATH=src:.` and `PYTHONHASHSEED=0`. Use a trusted
working directory outside the checkouts to create `FIFA_MEASUREMENT_ROOT`.
The measurement directory must be an absolute path without symlinks, owned by
the current user and inaccessible to other users. There is no fallback to a
system temporary directory for the evidence.
The local measurements pinned each fresh Linux process to CPU 0. Substitute an available
CPU consistently on other machines. Set `PYTHON`, `TOOLS`, `A` and `B` to absolute paths of
the interpreter, this directory and the two clean checkouts. Run from outside both trees.
The comparison uses a private directory with fixed labels, exclusive writes and a bounded
set of input files. Use the same private directory across all six runs and a separate,
fresh directory for any new series. The following commands use the original baseline
and fixture code pins. The driver at `30ed133d70cfcc8ab58703c21caf72fc8f3cbc50` produced
the archived measurements. The revised diagnostics have a new driver fingerprint.
Keep the six measurements together and never combine results from different drivers.

```bash
set -euC
umask 077
base=642e209574408af660c8c44713e6e6133812aad9
candidate=4f3cdc29642c312c64b47eb37a04880184b11782
export PYTHONPATH=src:. PYTHONHASHSEED=0
FIFA_MEASUREMENT_ROOT=$(mktemp -d "$(pwd -P)/fifa-fixtures.XXXXXXXX")
export FIFA_MEASUREMENT_ROOT
export TMPDIR="$FIFA_MEASUREMENT_ROOT"
for run in a1 b1 b2 a2; do
    case "$run" in
        a*) cd "$A" ;;
        b*) cd "$B" ;;
    esac
    taskset -c 0 "$PYTHON" "$TOOLS/fixtures.py" "$run"
done
cd "$A"
taskset -c 0 "$PYTHON" "$TOOLS/fixtures.py" ae
cd "$B"
taskset -c 0 "$PYTHON" "$TOOLS/fixtures.py" be
"$PYTHON" "$TOOLS/proof.py" "$base" "$candidate" --measurements
taskset -c 0 "$PYTHON" "$TOOLS/graph.py" > "$FIFA_MEASUREMENT_ROOT/graphs.jsonl"
taskset -c 0 "$PYTHON" "$TOOLS/controls.py"
taskset -c 0 "$PYTHON" "$TOOLS/controls.py" --standalone
"$PYTHON" -m pytest tests/application/test_fifa_report_fixtures.py
```

At the diagnostics head, `python -m pytest tests/tools/test_fifa_measurement_integrity.py`
checks all six recorded labels, their mean values and rejection of 48 substitutions.
It also tests invalid event sequences and totals on a small in-memory example.
On POSIX it rejects non-private or linked measurement paths, unknown input names
and links to another file.
It runs in a separate process with its own inputs and creates no application data.
It does not replace any of the real measurements.

The fault harness binds both exports to the two reviewed commits. It takes no Git
revision from the command line. A new experiment needs its own reviewed pair.

The ABBA runs use existing pytest telemetry without wrapping the report builders.
The separate evidence runs wrap only the test module’s imported builder, invoke it
unchanged and fingerprint its full return value. The controls export both exact
commits under a temporary directory before injecting any fault. Only run these
scripts against trusted project checkouts.
