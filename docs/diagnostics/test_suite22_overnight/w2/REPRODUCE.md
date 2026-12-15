# Reproduce the W2 audit on Linux

[Findings and scope](README.md) distinguish ordinary runs, controlled
comparisons, deliberate failures and the guarded experiment. The commands
use local disposable worktrees. Run them from a checkout containing this
directory with all four Git objects available.

Activate a Python 3.11 environment with the hashed Fast CI Linux lock.
Use the default interpreter flags with assertions enabled. Start outside
CI, without engine, pytest or global-slot overrides.
The measurements used Python 3.11.16 and SQLite 3.53.1. Use one available
logical CPU for all timings. Keep these temporary directories separate from
any careers or supplied files.

A, C, B and F form a linear history. Their roles are integration control,
PR replay, intermediate guard and final guard respectively. See the exact
[pins and covered contracts](contracts.json).

```bash
set -euo pipefail
D="$PWD/docs/diagnostics/test_suite22_overnight/w2"
PY=$(python -c 'import sys; print(sys.executable)')
out=$(mktemp -d)
A="$out/control"
C="$out/pr-replay"
B="$out/intermediate"
F="$out/final"
git worktree add --detach "$A" 642e209574408af660c8c44713e6e6133812aad9
git worktree add --detach "$C" 9de931740fd814fa214ecda4016be149153db558
git worktree add --detach "$B" 7a1f0d48f614335065b6ffc6bba2b0a747928391
git worktree add --detach "$F" 75a3bf5cca8f632a6e854685cbef2c09f2cdf906
"$PY" -m pip check
lock=4602ae214a9ad7a72dc975767e064e9a8034f8b5b28780cb7a843ca9bed38b4f
printf '%s  %s\n' "$lock" "$A/.github/requirements/fast-ci-linux.lock.txt" | sha256sum --check
```

### Offline check

Before any new run, validate the published exchange sequence with
`python docs/diagnostics/test_suite22_overnight/w2/summarize_http.py --verify-archive`.
The check reproduces the exchange hashes, per-node protocol expectations
and Restore targets. It also tries 22 same-count mutations in memory.
An archive check only tests consistency. It gives no new execution evidence.

## Timings and controlled histories

The interrupted experiment used A2, B1 and B2. It has no valid fourth
measurement. The next four commands from A3 to A4 form a fresh series.
Sporting comparison needs the private SQLite files after the runs exit.
Fresh UUIDs will produce new histories.

```bash
export PYTHONPATH=src:. PYTHONHASHSEED=0 TMPDIR="$out"
(cd "$A" && taskset -c 2 "$PY" "$D/measure.py" "$out/A2")
(cd "$B" && taskset -c 2 "$PY" "$D/measure.py" "$out/B1")
(cd "$B" && taskset -c 2 "$PY" "$D/measure.py" "$out/B2")
"$PY" "$D/compare_sport.py" "$out/A2" "$out/B1" "$out/B2"

(cd "$A" && taskset -c 2 "$PY" "$D/measure.py" "$out/A3")
(cd "$F" && taskset -c 2 "$PY" "$D/measure.py" "$out/F1")
(cd "$F" && taskset -c 2 "$PY" "$D/measure.py" "$out/F2")
(cd "$A" && taskset -c 2 "$PY" "$D/measure.py" "$out/A4")
"$PY" "$D/compare_sport.py" "$out/A3" "$out/F1" "$out/F2" "$out/A4"
"$PY" "$D/summarize.py" "$out/A3" "$out/F1" "$out/F2" "$out/A4"
(cd "$A" && taskset -c 2 "$PY" "$D/replay_identity.py")
(cd "$A" && taskset -c 2 "$PY" "$D/compare_history.py" "$out/reverseA")
(cd "$F" && taskset -c 2 "$PY" "$D/compare_history.py" "$out/reverseF" "$out/reverseA/report.json")
"$PY" "$D/summarize_http.py" "$out/reverseA" "$out/reverseF"
```

For the two standalone module representatives, use these exact IDs.

```bash
(cd "$F" && taskset -c 2 "$PY" "$D/measure.py" "$out/solo-eight-52" \
  'tests/api/test_calendar_followup_eight_knockout_flow.py::test_real_eight_knockout_save_replay_week_and_restore[52]')
(cd "$F" && taskset -c 2 "$PY" "$D/measure.py" "$out/solo-scored-80" \
  'tests/api/test_calendar_followup_scored_knockout_flow.py::test_scored_later_knockout_authentic_points_save_and_recovery[80]')
"$PY" "$D/summarize.py" --representatives "$out/solo-eight-52" "$out/solo-scored-80"
```

## Deliberate faults, planner and neighboring fixtures

The fault probes print JSON on their last line. An intentional pytest failure
is expected for the three `caught` probes. Their wrappers require a single
successful opening response, the exact assertion and the injected dictionary
key. They reject unrelated failures. The `missed` reproduction requires the
vulnerable replay to pass despite the injected response fault.

```bash
(cd "$B" && taskset -c 2 "$PY" "$D/probe_capture.py" initial)
(cd "$F" && taskset -c 2 "$PY" "$D/probe_capture.py" final)
(cd "$C" && taskset -c 2 "$PY" "$D/probe_fixture.py" replay)
(cd "$B" && taskset -c 2 "$PY" "$D/probe_fixture.py" guarded)
(cd "$F" && taskset -c 2 "$PY" "$D/probe_fixture.py" guarded)
(cd "$A" && taskset -c 2 "$PY" "$D/probe_opening.py" caught)
(cd "$C" && taskset -c 2 "$PY" "$D/probe_opening.py" missed)
(cd "$B" && taskset -c 2 "$PY" "$D/probe_opening.py" caught)
(cd "$F" && taskset -c 2 "$PY" "$D/probe_opening.py" caught)
(cd "$F" && GITHUB_EVENT_NAME=critical_partition_acceptance taskset -c 2 "$PY" -m pytest \
    tests/api/test_followup_week_two_seed.py tests/tools/test_run_pr_critical_shard.py \
    tests/tools/test_pytest_telemetry.py tests/tools/test_verify_critical_matrix.py \
    tests/application/test_ci_acceptance_phase_policy.py)
(cd "$A" && taskset -c 2 "$PY" tools/run_pr_critical_shard.py --audit --telemetry-dir "$out/planA")
(cd "$B" && taskset -c 2 "$PY" tools/run_pr_critical_shard.py --audit --telemetry-dir "$out/planB")
(cd "$F" && taskset -c 2 "$PY" tools/run_pr_critical_shard.py --audit --telemetry-dir "$out/planF")
(cd "$A" && taskset -c 2 "$PY" "$D/probe_neighbors.py" collect)
(cd "$A" && taskset -c 2 "$PY" "$D/probe_neighbors.py" storage)
(cd "$A" && taskset -c 2 "$PY" "$D/probe_neighbors.py" slots)
```

The guard-only source diff from
`git diff --abbrev=9 --binary 9de931740..75a3bf5cc` has SHA-256
`90186dcf65818570b28b6aad23774b97b3e144db8cf38050bc3e3c1ef8c4a915`.
A read-only `git apply --check` succeeded against the relevant original
#2190 files exported at `3bb106e5`. The real tests here use A, B, C and F as
pinned above. Re-evaluate the exact combined checkout before any adoption.
Leaving the integration base unchanged preserves the original warm paths.
There is no production migration to roll back.

This is an internal test-only review with synthetic fixture inputs and no
new dependency or third-party content. Treat it as engineering evidence
for the pins shown here. It grants no external distribution clearance.
The owner retains every decision on integration and test policy.
