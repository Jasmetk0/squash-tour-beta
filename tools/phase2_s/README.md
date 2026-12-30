# Phase II stability checks (#2481, HOLD)

Use a fresh Linux x86-64 environment, Python 3.11 or 3.12 and C++17.
From the root of each disposable checkout, with a working loopback interface:

```bash
python -m pip install --only-binary=:all: --require-hashes -r .github/requirements/fast-ci-linux.lock.txt
python -m pip check
export PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_COMPILED_CANONICAL=off
unset GITHUB_EVENT_NAME SQUASH_GEN2_PROFILE SQUASH_GEN2_MAX_READERS
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
base=a67574fa6f28b89820ff3126b68d9f07d05cae7f
python -m tools.phase2_s.regression --since "$base"
python -m tools.phase2_s.regression draw saved --run
python -m tools.phase2_s.regression recovery idempotence replay cross-run --run
```

The selector prints commands by default. It maps committed changes under
`src` and `tests` and stops on unreviewed paths. Run only one measurement
at a time. `--run` preserves pytest failures and existing test timeouts.
An unmodified Recovery matrix can still fail if this machine cannot grant
an automatic reader. The additional capacity probe uses real processes.
The proposal for changing the original test is separate.

## Regression plan

| Group | Reason | Planning allowance per group on 4 Linux CPUs |
| --- | --- | --- |
| draw | v8/v9 physical seats, LL order, WC reserves, close snapshot, played Q | minutes, loopback and SQLite |
| saved | Repaired Main through Finals, restart, original BYE, stale command rejection and root Replay | minutes, isolated SQLite |
| recovery | Full switch matrix, load readers, worker loss, fallback and shutdown | tens of minutes, spawn and free RAM for automatic readers |
| replay | Immutable legacy RNG fixtures, segmented Replay including Restore and Fork, cache retention | tens of minutes, subprocesses |
| idempotence, cross-run | Command retry, crash recovery, ownership of Saved sources and Draw | seconds to minutes, independent servers |
| f, m, math | Only on trees containing the respective test files below | minutes to tens of minutes, native build |
| volume, large | A owns 1,620-edition pagination and W52, eight large fields over two seasons | separate long runs, reserve a full machine and monitor RAM and disk |

After coordination, print `python -m tools.phase2_s.regression volume large`.
Keep each module's scenarios together so the paired tests share setup. The
large campaign previously exceeded 1,200 seconds in setup. No adjusted
limits. These are planning estimates, not measured speedups. No release
gate, workflow, browser or full regression is replaced by this tool.

## Reconstruct the independent arms

Start each arm with a **new disposable worktree** at the same S SHA. Supply
only one of F, M, or F then M to the function below. No merges or changes
to source refs. Check the full staged tree before building in each arm.

```bash
f=ac9f782754bce97630e84c98ef5833409c8d1ddb
m=b634bfde416224cb7fa1155d26303f322d76c951
apply_s_dependency() (
    set -euo pipefail
    git merge-base --is-ancestor "$base" "$1"
    mapfile -t paths < <(git diff --name-only "$base" "$1")
    git diff --cached --exit-code "$base" -- "${paths[@]}"
    git diff --binary "$base" "$1" | git apply --index --check
    git diff --binary "$base" "$1" | git apply --index
    git diff --cached --exit-code "$1" -- "${paths[@]}"
    git diff --cached --check
    git write-tree
)
# Example for S+F+M
apply_s_dependency "$f"
apply_s_dependency "$m"
# Rebuild and check the native module here, then run the chosen groups.
python -m tools.phase2_s.regression f m --run
```

On an unmodified base with only the S probe copied in, create a Python
reference. Supply the same absolute reference path to each arm and a new
output directory for every run. Each comparison generates two synthetic W52
careers (seed 803, population 24). Keep the JSONL and SQLite outputs outside
the checkout. The probe checks complete serialized match details, rally
logs, revision lineage, arithmetic samples and Replay. Both creation inputs
and IDs must agree here. Use separate sporting comparisons for unrelated IDs.

```bash
python -m tools.phase2_s.determinism python "$reference"
# In each S, S+F, S+M and S+F+M checkout
for mode in python native fallback verify; do
    python -m tools.phase2_s.determinism "$mode" "$arm_output/$mode" --compare "$reference"
done
```

Add `--require-reader-scope` on both arms containing F. Before F, a
closed v3 event can be validated under legacy arithmetic even when output
bytes match. Native match RNG and native v3 arithmetic are separate. A
GCC build on the base may run the former while falling back to Python for
the latter. Replay uses reference arithmetic. Inspect the reported backend
for each mode. Process tracing makes these correctness runs unsuitable for
performance claims.

## Dependency inventory at C 299e0c95a19fd0d880d11d59741690e692914381

F and M are already ancestors of C. Never apply them again on C.
Only the reviewed F and M ranges above are full independent deltas here.
Other rows are an inspection guide for their owners. No permission to
activate experimental switches is implied. Switch names omit `SQUASH_GEN2_`.

| Source | Boundary and dependency | Checks and switches |
| --- | --- | --- |
| F, base → ac9f78275 | 545e44493, f61354ac5, df749240e, ac9f78275 together. Stop readers and propagate the career arithmetic, including Admin closed reads. | group f, recovery, READ_V2, ARCHIVE_READERS, FINALS_AHEAD |
| M, base → b634bfde4 | Six commits from 59a65153f through the serializer and workload guards in b634bfde4. Keep hash encoder, segments, engine and stamina together. | group m, NATIVE_MATCH_RNG, CPP_CANONICAL, fixed Python reference |
| CP-012, a3ece3526 → afdf42440 → 05fc7554b | Diagnostic only on S+F+M. Select just math_fast.hpp and both arithmetic tests. The archive_facts.py hunk depends on C closing facts and fails to apply to S. | group math, CPP_CANONICAL on/verify, check the v3 backend |
| 065ef078d over 523000f43 | Claude's capacity test and support helper, no runtime delta needed for S | test_gen2_recovery_reader_capacity, ARCHIVE_READERS=load |
| a8672cbde → a28155a4a, 2bb5db382 through 24abe47a1 | C experiments, reader and compact-history dependencies, overlap with F | test_gen2_closing_facts, test_gen2_window_readers. Leave CLOSING_FACTS and WINDOW_READERS off |
| 17870b63b through b18550355 | Changes when history verification finishes, separate owner decision | test_head_check. Leave VERIFIED_HEADS=background off |
| 581d29ba6 over 41ceb1371 | Viewer result scope depends on the F inspection API. H owns HTTP coverage. | test_gen2_viewer_result_arithmetic |
| ecd910cc4 → 88ab0f708, 122f0ec33 → f59f979cf | C page scope and past seasons. Verify cache invalidation on writes. | test_gen2_page_read_scope, test_gen2_saved_seasons, DRAW_PLAN_REUSE |
| f36038f52 through 429c4ef64 | C retained Entry lists and closed projections. Include 3da2847c5 review corrections. | test_shown_entry_decision, test_gen2_closed_seasons, test_gen2_saved_entries_lookup_reuse |
| 20587cb80 through a8d4ed305, 330a2d9fa through 299e0c95a | C strict event loans, lifecycle cleanup, Viewer retention. CP-023 depends on these and belongs to P. | test_gen2_strict_events, test_gen2_managed_branch_switch, test_gen2_saved_reader. Requires native writer and verified heads for reuse. |

For a joint candidate, repeat the selected checks on the final tree, then
coordinate W52 gates, FAX root Replay, K-27, Windows and the broader
pre-alpha gates in docs/PRE_ALPHA_TEST_POLICY.md. See #2481 for measured
results, failures and the exact tested SHAs.
