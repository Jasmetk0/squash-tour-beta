# Experiment 07 round 13 — regression gate accepted; scale probe triggered

[Run 47062879802](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47062879802), job 144102463564 SUCCESS, regression measured commit 0f53a0aa4b5f4150b3445afbeae97419ec3084a7. [Artifact 15698006753](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47062879802/artifacts/15698006753), ZIP SHA-256 1dc3ad4524605eeab0f950c528a3221b34f3acc9689859e415f33b9d84abf298. Source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989 preserved, exact same B runtime install as round 9. Original native tests selected explicitly, real HTTP/SQLite fixtures and actual call-site observer. 15 passed in 352.72 seconds, 1332 warnings (not errors; not a clean warning-free run), exit code 0. No skips or failures in selected tests. 75 candidate calls supplied the reused fingerprint, 0 missing. This is a targeted suite, not whole-project acceptance. No timing conclusions from these safety tests.

## Verified cases (actual job log)
```text
tests/api/test_native_full_simulation_prepared_step.py::test_prepared_step_equals_original_path_bytes_with_half_the_authentication[original] PASSED [  6%]
tests/api/test_native_full_simulation_prepared_step.py::test_prepared_step_equals_original_path_bytes_with_half_the_authentication[fork] PASSED [ 13%]
tests/api/test_native_full_simulation_prepared_step.py::test_prepared_step_equals_original_path_bytes_with_half_the_authentication[global] PASSED [ 20%]
tests/api/test_native_full_simulation_prepared_step.py::test_commit_between_read_and_write_takes_the_original_path PASSED [ 26%]
tests/api/test_native_full_simulation_prepared_step.py::test_prepared_child_requires_the_same_head_draft_and_parent_bytes[branch] PASSED [ 33%]
tests/api/test_native_full_simulation_prepared_step.py::test_prepared_child_requires_the_same_head_draft_and_parent_bytes[draft] PASSED [ 40%]
tests/api/test_native_full_simulation_prepared_step.py::test_prepared_child_requires_the_same_head_draft_and_parent_bytes[parent] PASSED [ 46%]
tests/api/test_native_full_simulation_prepared_step.py::test_working_draft_change_between_phases_is_never_overwritten PASSED [ 53%]
tests/api/test_native_full_simulation_prepared_step.py::test_pause_between_read_and_write_then_continue PASSED [ 60%]
tests/api/test_native_full_simulation_prepared_step.py::test_original_progress_reuses_only_exact_tour_and_receipt_inputs PASSED [ 66%]
tests/api/test_native_full_simulation_prepared_step.py::test_lease_expiry_between_read_and_write_writes_nothing PASSED [ 73%]
tests/api/test_native_full_simulation_prepared_step.py::test_pending_child_from_original_path_recovers_by_exact_retry PASSED [ 80%]
tests/api/test_native_full_simulation_tasks.py::test_native_task_real_transition_save_target_restart_and_original_replay PASSED [ 86%]
tests/api/test_native_full_simulation_tasks.py::test_native_child_rollback_commit_crash_exact_recovery_and_stale_concurrent_worker PASSED [ 93%]
tests/api/test_native_full_simulation_tasks.py::test_native_season_review_and_safe_pause_survive_restart_without_automatic_approval PASSED [100%]
```

```json
{
  "native_missing": 0,
  "native_supplied": 75,
  "pytest_exit_code": 0,
  "selected_test_nodes": [
    "tests/api/test_native_full_simulation_prepared_step.py::test_prepared_step_equals_original_path_bytes_with_half_the_authentication",
    "tests/api/test_native_full_simulation_prepared_step.py::test_commit_between_read_and_write_takes_the_original_path",
    "tests/api/test_native_full_simulation_prepared_step.py::test_prepared_child_requires_the_same_head_draft_and_parent_bytes",
    "tests/api/test_native_full_simulation_prepared_step.py::test_working_draft_change_between_phases_is_never_overwritten",
    "tests/api/test_native_full_simulation_prepared_step.py::test_pause_between_read_and_write_then_continue",
    "tests/api/test_native_full_simulation_prepared_step.py::test_original_progress_reuses_only_exact_tour_and_receipt_inputs",
    "tests/api/test_native_full_simulation_prepared_step.py::test_lease_expiry_between_read_and_write_writes_nothing",
    "tests/api/test_native_full_simulation_prepared_step.py::test_pending_child_from_original_path_recovers_by_exact_retry",
    "tests/api/test_native_full_simulation_tasks.py::test_native_task_real_transition_save_target_restart_and_original_replay",
    "tests/api/test_native_full_simulation_tasks.py::test_native_child_rollback_commit_crash_exact_recovery_and_stale_concurrent_worker",
    "tests/api/test_native_full_simulation_tasks.py::test_native_season_review_and_safe_pause_survive_restart_without_automatic_approval"
  ]
}
```

## Next scale gate

Regression passed; modify only isolated experiment workflow to invoke prepared 32-player scale runner. Same branch, one Linux job, existing 15min timeout, locked dependencies, baseline source tree check, shell syntax check. Same generated 32-player fixture for audit and A1 B1 B2 A2, 2 four-player editions, 2 native next-slot children, Week Transition to W5, explicit Saves, unchanged history, exact cold inspection and actual 32-player count. Command: bash scripts/experiments/engine_speed_07_checkpoint_scale.sh /tmp/exp07-scale-32. No changes to src, no common CI workflow or matrix. No scale timing yet. If timeout or fixture validation failure occurs, retain partial evidence and investigate; do not claim speedup or weaken guards. Compare paired metrics only within this runner, compare 8-player and 32-player descriptively. If positive, make a documented recommendation for independent production review rather than merging experiment. DO NOT MERGE.
