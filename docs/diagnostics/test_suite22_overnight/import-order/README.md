# Independent collection of calendar and entry-slot tests

Two modules could fail before their first assertion. On `642e209574408af660c8c44713e6e6133812aad9`, collecting the calendar adapter alone could not resolve `test_season_point_awards_service`. Collecting entry decision slots alone could not resolve `test_authoritative_slot_matches`. Both commands exited 2. Listing both first in a five-module command produced the same two errors. The 25 node lines from the remaining files were an incomplete collection. Reversing the arguments collected 42.

The tested source is `cd3e5eac10b3d7f6b89c207944b4cdbf4ea2e54f`, including the final import grouping. This record was added afterwards. No production source, pytest fixture definition, marker, selector, shard command or workflow file changed. The evidence covers local checks on these pins. Review and final-head CI remain separate.

## What depended on order

With pytest's default prepend mode, collecting application tests can put their directory on the import path. Admin points and point breakdowns also inserted it globally. The calendar and SQLite tests were therefore sensitive to what pytest collected first.

Six imports now use `tests.application`. The two global path edits and their unused `sys` imports are gone.

* The calendar adapter uses `make_points_service`. Point awards and Admin points both use `_persist_synthetic_package`. Event results use `make_match_service`, which imports `first_event_id` and `make_service` from the entry-list tests.
* The entry-slot store tests obtain the real SQLite `session_at` builder from the authoritative slot tests.

An AST comparison of the seven files accounted for these changes and three import relocations. All 79 top-level function or class definitions retained their bodies and decorators. The same 330 assert statements remain across all scopes. An independent Git-object review identified the risk of two Python module objects for one source file. The runtime probes below checked it in both collection orders.

## Verification

[Machine-readable observations](verification.json) include exact node IDs for the 85-case run, file digests, the paired failure controls, observed module keys and individual process measurements.

| Scope | Base | Tested source |
| --- | --- | --- |
| Full default collection | 7,859 nodes, 5,159 marked critical | Same ordered IDs, fixture names and marker names |
| Calendar adapter by itself | Import error | 1 passed |
| Entry decision slots by themselves | Import error | 16 passed |
| Five consumers and controls, calendar first | Two collection errors | 42 passed |
| Same five modules in reverse | 42 passed | 42 passed |
| Providers followed by those five modules | 85 passed | 85 passed |
| Same groups with consumers first | No base run in this order | 85 passed |

Both five-module orders and all five individual CLI collections also succeeded in fresh processes. Separate direct CLI executions of the calendar and SQLite modules verified the same 1 and 16 cases through pytest JUnit reports without the custom observer. All seven edited files ran individually on the tested source. The expanded run covers **60 test definitions in the edited files, 63 cases**. The four corruption variants in `test_incompatible_or_tampered_stored_bytes_are_rejected_on_reopen` account for the difference. Of the 63 cases, 25 were marked critical, one smoke and 37 unmarked. Restricting local verification to critical tests would have missed 38 cases.

The 22 additional cases cover ranking preparation, entry-list helpers and three slot contracts. The 85 cases represent 79 test definitions. Repeated orders exercise the same cases. The full collection numbers are inventory counts only.

For 199 collected cases in 12 relevant modules the observer also compared test source, parameter digests and fixture definitions including scope, dependency names and source. These matched on both pins. In the actual runs the observer checked setup, call and teardown individually, with no skips or expected failures. Identical argument orders produced matching observed fixture setup sequences. Swapping the two groups preserved the multiset. The 85-case runs each reported 428 SQLAlchemy deprecation warnings.

## Module identity and remaining risk

In the candidate's isolated calendar and SQLite processes, the providers loaded only by qualified name. Neither process acquired a search path entry for `tests/application`. In the expanded runs the five directly relevant providers each appeared under both their bare and qualified names. The same file can produce **distinct module objects**.

In full collection, event results, match and point awards gained this second identity. Entry list, authoritative slots and event simulation already used both spellings. For each pair the observed source paths, helper source hashes and imported production class identities agreed. The two `WEEK` objects were distinct, equal, frozen `RankingWeek` values containing two integers. No claim is made that patching one module object updates the other. The replay guards in the match tests patch the production class. A future mutable module registry or a patch by test-module name warrants another review. Moving such state into dedicated support modules would avoid depending on dual imports.

An AST scan of 843 tracked Python files under `tests` and `tools/tests` found 187 bare test-to-test imports on the base and 181 on the tested source. The three remaining cross-directory edges are deferred. The unchanged ranking smoke test can add `tests/application` during execution. Both five-file orders observed the path absent after collection and present at exit. Two imports in `tests/support/full_simulation_http_flow.py` run inside helpers. This change leaves those paths, same-directory imports and non-default import modes outside its guarantee. It provides no basis for narrowing shard collection.

## Negative controls

In a disposable export each of the six import lines was independently reverted in memory. Without the application directory, the bare import raised the expected `ModuleNotFoundError`. A process-local module of the same bare name silently supplied the wrong object to that reverted import. The actual qualified import resolved the expected helper object and source file in every case.

Another pair of isolated exports exercised the real tests on both pins. The Admin points control was listed first. On the base, collecting its module added the path before either consumer was imported. The healthy triplet passed. Only test helpers were then changed in these temporary copies. Before returning, `make_points_service` cleared events for season `2000/2001` and persisted that registry. Separately, `session_at` committed a read-only Run matching the scope that the test expects to write. Both consumers failed at call time with the same signatures on both pins. Admin remained green. Neither fault was committed.

## Reproduction

Run from the repository root in an isolated environment with `.github/requirements/fast-ci-linux.lock.txt`. The recorded Linux environment used CPython 3.11.16, pytest 9.2.0 and SQLite 3.53.1. All 25 pinned package versions matched. Use a fresh process for each invocation.

```bash
set -euo pipefail
export PYTHONPATH=src PYTHONHASHSEED=0
calendar=tests/api/test_calendar_package_run_adapter.py
slots=tests/infrastructure/test_run_entry_decision_slots.py
points=tests/api/test_admin_points_api.py
breakdowns=tests/api/test_point_breakdowns_api.py
ranking=tests/api/test_ranking_preparation_preview_api.py
group=("$calendar" "$slots" "$points" "$breakdowns" "$ranking")
reverse=("$ranking" "$breakdowns" "$points" "$slots" "$calendar")
authority=tests/application/test_authoritative_slot_matches.py
providers=(
  tests/application/test_season_event_results_service.py
  tests/application/test_season_match_service.py
  tests/application/test_season_point_awards_service.py
  tests/application/test_season_entry_list_service.py
  "$authority::test_same_slot_frozen_snapshot_and_iteration_order_independence"
  "$authority::test_persisted_supported_main_draw_is_adopted_as_slot_truth"
  "$authority::test_driver_split_then_next_slot_closes_once_and_rejects_stale"
)
collect=(python -m pytest -o addopts= --collect-only -q)
run=(python -m pytest -o addopts= -o tmp_path_retention_policy=failed -q --durations=10)
"${collect[@]}"
for path in "${group[@]}"
do
  "${collect[@]}" "$path"
done
"${collect[@]}" "${group[@]}"
"${collect[@]}" "${reverse[@]}"
for path in "${group[@]}" "${providers[@]:0:3}"
do
  "${run[@]}" "$path"
done
"${run[@]}" "${group[@]}"
"${run[@]}" "${reverse[@]}"
"${run[@]}" "${providers[@]}" "${group[@]}"
"${run[@]}" "${group[@]}" "${providers[@]}"
```

The block runs on the tested source and stops on failure. For the base, run each collection command in a separate process to preserve both expected errors. These commands reproduce scope and ordering. The extra instrumentation used a read-only pytest plugin with fresh `pytest.main` processes, isolated temporary directories and no bytecode writes. The base CLI group observations came from a separate checkout. The observed base runs used a 5,072-file Git export, including all test and runtime source. Its tracked contents were verified against Git blobs before and after the probes. The exported paths are listed in the JSON.

The Ruff 0.17.7 default check over the seven files still reported three pre-existing I001 findings and one pre-existing F841, down from five findings. No suppression was added. Process CPU, elapsed time, memory and block I/O are recorded for context. Shared CPU load varied and the candidate full collection moved between CPUs. These runs establish no timing improvement or runner-minute savings.
