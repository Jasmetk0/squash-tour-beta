# Phase 10F · Test Suite comparison and Fast CI boundary

This adds an **opt-in local diagnostic**; it changes no workflow, status,
protection, test marker, selection rule, or runtime default. An unfiltered
plan and a scoped worker both use the same locked pytest and current weighted
planner. The planner retains every reviewed critical ID and a whole-module,
exact ordered roster per shard. The worker starts no tests if its **actual**
pytest collection disagrees on case order, resolved fixture names, or marker
names. Nothing is attested to GitHub. Collection parity does not guarantee
fixture values, import-time side effects, or arbitrary plugin behavior.

## Measured result on the locked Phase 10E runtime

Runtime parent `f773910352d5a2ff9e6bb7f7b4610bde6ee1820c`; measured probe-only
head `cf2b98af55f7761ef0b9f00cdb41b357a30df779`, tree
`e4eb6587d17a4d321b6382cf99f5617de624555f`. Its only difference from the
parent is the local probe. Python 3.11.18, SQLite 3.55.0, Linux x86_64; Fast CI lock verified and `pip check` clean.
The full plan retains 5,159 frozen IDs and 620 additions. Exact ordered
collection, resolved fixture names and marker sequences matched for all
13 scoped partitions (5,779 IDs total, no overlap).

| Sample | Cases | Collection (s) | Pytest wall (s) | Parent CPU (s) | Parent peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full plan | 5,779 | 63.72 | 65.38 | 65.63 | 365.5 |
| Fastest scoped shard, 0 | 2 | 8.72 | 10.21 | 10.32 | 212.9 |
| Slowest scoped shard, 10 | 381 | 27.79 | 29.50 | 22.91 | 257.5 |
| Execution 1 (reference) | 9 | 81.03 | 100.45 | 72.37 | 369.6 |
| Execution 2 (scoped) | 9 | 10.07 | 25.89 | 11.82 | 229.9 |
| Execution 3 (scoped) | 9 | 9.48 | 24.93 | 12.06 | 223.9 |
| Execution 4 (reference) | 9 | 84.21 | 103.57 | 76.59 | 357.6 |

The bounded native ABBA executes the same nine cases in each arm,
including real repeatable native SQLite creation and authenticated
reopening in its existing subprocess. All 27 setup/call/teardown outcomes
passed and case/fixture/phase checksums are byte-identical across all four
reports. Median observed pytest wall was 102.01 s full versus 25.41 s scoped.
These fresh processes shared an active workspace with other checks; treat
these as local observations. Collection is reduced, not MatchEngine time.
Hosted runner-minutes, critical path and peak whole-process-tree memory
remain unmeasured; parent RSS is not summed with child peaks.

Full ordered case SHA-256 `9dba0b0f05394dc3d9fffb0e9ecfc414e0c67aedb6355968d01950331366fd11`;
local plan SHA-256 `8ea841e04fbfbcb522f277f25dcb2f20cdae01c20eb6d403344a984e33307600`;
bounded native outcome SHA-256 `c18ac95b869dcb2ae1df5a013d6bf5d08d5b399011ec08a75009c2d7bf97a082`.

The separate shared-W52-fixture scoped arm passed all seven tests in
`test_gen2_internal.py` and `test_native_working_checkpoint_fingerprint.py`
(8.75 s collection, 125.99 s pytest wall). The full-discovery comparison
process was externally killed after six progress dots while other processes
were active. No complete reference report or shared-fixture phase parity is
claimed. This trial was not repeated under resource contention.

Explicit-path collection also retained 27 domain tests (24 unmarked) and
17 standalone Earth tool tests. These are selection controls, not execution.

Local scoped-probe negatives plus existing Fast CI checkout/evidence/
preflight-wiring/scope and selector tests: **485 passed** (59.32 s). The new
negative controls exercise moved identity, changed manifest digest, duplicate
case, split module, untracked source, malformed fixture and order/fixture/
marker/missing case drift; the last four confirm no fixture starts.
No hosted job, protection edit, or Gen I test retirement.

## Reproduction on a clean pinned checkout

```sh
PY=/path/to/locked-venv/bin/python
out=$(mktemp -d)
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export GITHUB_EVENT_NAME=pull_request
"$PY" -m tools.check_fast_ci_python_lock
"$PY" -m pip check
"$PY" -m tools.compare_scoped_critical plan "$out/plan.json" --report "$out/full.json"
for i in $(seq 0 12); do
  "$PY" -m tools.compare_scoped_critical scoped "$out/plan.json" \
    --partition "$i" --report "$out/shard$i.json" || exit
done
n=0
for arm in reference scoped scoped reference; do
  n=$((n+1))
  "$PY" -m tools.compare_scoped_critical "$arm" "$out/plan.json" --report "$out/exec$n.json" \
    --probe tests/api/test_gen2_cooperative_history.py \
    --probe tests/api/test_gen2_native_creation.py \
    --probe tests/domain/test_match_result_outcome_integrity.py || exit
done
```

A probe uses complete modules from a single shard, not a bespoke `-k` filter.
`reference` collects all critical tests and selects those modules; `scoped`
collects only those modules. Compare `case_sha256`, `fixture_sha256`,
`phase_sha256` and phase counts, then interpret wall, CPU and peak RSS.
An exact plan is local to the same clean Git HEAD, lock, installed versions,
pytest settings and event. Keep failed/no-report executions separate; do not
replace a failed case with an older report. This can only measure a clean
synthetic checkout, never a developer's real career data.

## Fast CI Final: what remains with each owner

Local scope, checkout, verifier, selector and Final fixtures cover positive
lanes and negative cases such as a skipped/cancelled selected check, absent
phases, stale head/base, missing/corrupt/wrong-attempt artifacts, and the
latest failed/cancelled browser owner not being replaced by older green. These
run the repository classifier and Final shell against disposable provider
responses. They do not prove scheduler, live Jobs API or artifact retention.
Follow [the current adoption plan](FAST_CI_FINAL_ADOPTION.md):

- Fast CI owns its focused preflight/critical matrix, frontend/build/security
  as scoped and attestation of the current merge. It must not infer separate
  browser/release coverage from green Fast CI or from Draft skips.
- The four independently scheduled workflow families in the existing plan
  own browser boundaries, Saved player/Tour replay, entry timing, and
  career/season/follow scopes. A pending owner leaves Final non-green. Only
  once its exact merge-bound job and artifact exist should the coordinator
  verify a separately approved Final-only rerun for the same merge. A base
  change needs fresh exact evidence, and a later red owner remains red.
- First request an exact disposable same-repo browser-only proof, then the
  existing cheap docs/frontend/cancel/freshness cases and an approved fork
  proof if needed. Only then propose one combined approved mixed full backend
  run rather than repeating the matrix per lane. Keep existing protection;
  the coordinator and Radim own any later change. `merge_group` is separate.
- A future scoped-worker integration must retain the full audited planner,
  bind an immutable cross-runner manifest to run/attempt/merge/head/base/lock,
  prove upload/transfer/client freshness, and preserve the existing phase,
  skip, witness, aggregate, and hosted-runner-equality checks. Measure full
  shard execution including storage consumers and artifact overhead before
  changing defaults. The local plan digest is not a trusted runner receipt.

## Residual Gen I and responsibilities

- [`test_gen2_stock_migration_plan.py`](../../tests/api/test_gen2_stock_migration_plan.py)
  creates stock Saved v2 by real HTTP, exercises Dirty/clean migration gates
  and stock fork lineage, then checks current Saved Viewer Branch ownership.
  A parentless native career or native Fork has no such source to migrate.
- [`test_saved_v2_http.py`](../../tests/api/test_saved_v2_http.py)
  covers stock v1/v2 exact-history compatibility, retained format selection,
  failed late verification rollback and concurrent writes. A native L5
  archive round trip does not authenticate those stock readers/writers.
- [`test_calendar_native_tournament_result_closure_flow.py`](../../tests/api/test_calendar_native_tournament_result_closure_flow.py)
  is the one isolated expensive critical module in this plan. Its W52/W80
  stock API cases prove two calendars plus the Saved v8 capture and
  not-yet-official closure, exact retry and historical isolation. A native
  Q/Main publication has different checkpoints and is not a replacement.
- [`test_storage_fault_resilience_http.py`](../../tests/api/test_storage_fault_resilience_http.py)
  and the crash consumers share one real stock seed through private copies;
  keep their distinct transaction, retry, archive and full-simulation
  contracts. Managed L5's own crash tests are additive. Do not remove case IDs
  or lower witness thresholds to shrink CI; scope imports instead.
