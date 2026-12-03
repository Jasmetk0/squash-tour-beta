# Experiment 07 round 9 — H2b paired A/B accepted

**Promising narrow candidate; keep Draft DO NOT MERGE.**

[Run 47060945715](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47060945715), job 144095984962 SUCCESS; [artifact 15697289480](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47060945715/artifacts/15697289480). Exact measured commit c7d3b7366d217fe4e6e09e77a40fdc152383e1f4, unchanged source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989. Linux Azure x86_64, Python 3.11.18, locked Fast CI dependencies, saved_v2, PYTHONHASHSEED=0. One generated 8-player fixture, two parallel editions, fixed edition seed 891, two real next-slot children, manual review/confirmations and Saves, Week Transition to target week 5, 18 Saved revisions. Audit plus A1 B1 B2 A2 fresh processes on one runner, identical frozen input hashes. Candidate is runtime-only source substitution at the one existing blocker call; A unchanged, B supplies cp_fingerprint; no persisted src change. Reproduce pinned workflow and script engine_speed_07_checkpoint_ab.py at measured SHA. Audit not included in timing; cold reopen outside timed scenario.

Audit 38 supplied fingerprints matched fresh cp.fingerprint and original blocker output; one negative owner-drift check passed both ways. All four A/B reports passed and exactly matched normalized history, 18 Saved revisions, no table mismatches. SQLite quick_check and new Python/ApiServer cold inspection passed all four, same SHA256 e953aff62aed84f41a49539831d3232d0fa77e7bc33bcba437c4b9068fb5039c. Inputs unchanged by wrapper. Full concurrency and tampering acceptance not yet run; this is not production approval.

## Timing (median of two per side)

| Metric | A | B | change |
|---|---:|---:|---:|
| Worker wall s | 10.550 | 9.9685 | -5.512% |
| Worker thread CPU s | 9.6545 | 9.116 | -5.578% |
| Native context inclusive s | 4.448 | 3.608 | -18.885% |
| Transition blockers inclusive s | 0.618 | 0.005 | -99.191% |
| Writer lock s | 6.8965 | 6.6355 | -3.785% |
| Full scenario wall s | 39.762493 | 39.295201 | -1.175% |
| Full scenario process CPU s | 35.927448 | 35.838433 | -0.248% |
| Peak RSS KiB | 682994 | 686594 | +0.527% |

Worker times A1=10.567, B1=9.972, B2=9.965, A2=10.533 s. Both B faster than both A for worker, but full scenario B2 almost ties A2. Timer overhead included; inclusive phase metrics overlap. 0.403–0.833 s baseline blocker variation vs 0.005 s both B. No extrapolation to full seasons or long histories; four samples only, one runner; overall CPU effect small. The 99% phase reduction does not equal 99% simulation gain. Candidate merits one targeted real native regression run for concurrent snapshot changes, lease/stop/pause and tamper; then scale test a larger fixture if practical, and present to supervisor for independent production PR consideration. Preserve explicit Save and all independent authentication. Do not merge this Draft or branch workflow. No competing production changes.

## Exact A/B comparison from successful log

```json
{
  "cold_hashes": {
    "A1": "e953aff62aed84f41a49539831d3232d0fa77e7bc33bcba437c4b9068fb5039c",
    "A2": "e953aff62aed84f41a49539831d3232d0fa77e7bc33bcba437c4b9068fb5039c",
    "B1": "e953aff62aed84f41a49539831d3232d0fa77e7bc33bcba437c4b9068fb5039c",
    "B2": "e953aff62aed84f41a49539831d3232d0fa77e7bc33bcba437c4b9068fb5039c"
  },
  "cold_inspection_equal": true,
  "history_equal": true,
  "history_mismatches": {},
  "input_sha256": {
    "input.json": "c66a08e0a52aa3f586e182346d457cee2159af8734686d4902af2a9efa52f017",
    "start.db": "4a2ae3981b7999a69d5079aa7782f58ec55f31726713797c4d2a2e1f9429193d"
  },
  "medians": {
    "native_context_s": {
      "A": 4.448,
      "B": 3.6079999999999997,
      "change_pct": -18.88489208633095
    },
    "process_maxrss_kib": {
      "A": 682994,
      "B": 686594,
      "change_pct": 0.5270910139766993
    },
    "scenario_process_cpu_seconds": {
      "A": 35.92744773049999,
      "B": 35.83843276,
      "change_pct": -0.24776313410211914
    },
    "scenario_wall_seconds": {
      "A": 39.76249266249999,
      "B": 39.29520131599999,
      "change_pct": -1.1752063696466863
    },
    "transition_blockers_s": {
      "A": 0.618,
      "B": 0.005,
      "change_pct": -99.19093851132686
    },
    "worker_thread_cpu_seconds": {
      "A": 9.6545,
      "B": 9.116,
      "change_pct": -5.577709876223535
    },
    "worker_wall_seconds": {
      "A": 10.55,
      "B": 9.968499999999999,
      "change_pct": -5.51184834123225
    },
    "worker_writer_lock_seconds": {
      "A": 6.8965,
      "B": 6.6355,
      "change_pct": -3.7845283839628707
    }
  },
  "metrics": {
    "A1": {
      "native_context_s": 4.425,
      "process_maxrss_kib": 681936,
      "scenario_process_cpu_seconds": 35.771002216999996,
      "scenario_wall_seconds": 39.915341811999994,
      "transition_blockers_s": 0.833,
      "worker_thread_cpu_seconds": 9.643,
      "worker_wall_seconds": 10.567,
      "worker_writer_lock_seconds": 6.891
    },
    "A2": {
      "native_context_s": 4.471,
      "process_maxrss_kib": 684052,
      "scenario_process_cpu_seconds": 36.083893243999995,
      "scenario_wall_seconds": 39.60964351299998,
      "transition_blockers_s": 0.403,
      "worker_thread_cpu_seconds": 9.666,
      "worker_wall_seconds": 10.533,
      "worker_writer_lock_seconds": 6.902
    },
    "B1": {
      "native_context_s": 3.589,
      "process_maxrss_kib": 685780,
      "scenario_process_cpu_seconds": 35.650586825,
      "scenario_wall_seconds": 38.98390844099998,
      "transition_blockers_s": 0.005,
      "worker_thread_cpu_seconds": 9.109,
      "worker_wall_seconds": 9.972,
      "worker_writer_lock_seconds": 6.656
    },
    "B2": {
      "native_context_s": 3.627,
      "process_maxrss_kib": 687408,
      "scenario_process_cpu_seconds": 36.026278695,
      "scenario_wall_seconds": 39.606494190999996,
      "transition_blockers_s": 0.005,
      "worker_thread_cpu_seconds": 9.123,
      "worker_wall_seconds": 9.965,
      "worker_writer_lock_seconds": 6.615
    }
  },
  "order": [
    "A1",
    "B1",
    "B2",
    "A2"
  ],
  "source_tree": "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989"
}
```

## Audit

```json
{
  "supplied": 38,
  "drift_negative": 1
}
```

## Worker call counts (all 5 reports)
```json
[
  {
    "passed": true,
    "revision_count": 18,
    "worker_calls": {
      "_apply": 6,
      "_context": 7,
      "_prepare_from_context": 3,
      "_transition_blockers": 8,
      "_transition_candidate": 1,
      "_validated_branch_revision_lineage_in_session": 9,
      "_validated_saved_revision_in_session": 139,
      "authenticate_children": 10,
      "driver._install_calendar_step": 3,
      "driver._install_prepared_step": 3,
      "driver._read_prepared_step": 5,
      "driver._simulate_full_path": 1,
      "native_context": 6,
      "prepare_global_slot": 8,
      "task._finish": 5,
      "validate_native_parent": 16
    }
  },
  {
    "passed": true,
    "revision_count": 18,
    "worker_calls": {
      "_apply": 6,
      "_context": 7,
      "_prepare_from_context": 3,
      "_transition_blockers": 8,
      "_transition_candidate": 1,
      "_validated_branch_revision_lineage_in_session": 9,
      "_validated_saved_revision_in_session": 139,
      "authenticate_children": 10,
      "driver._install_calendar_step": 3,
      "driver._install_prepared_step": 3,
      "driver._read_prepared_step": 5,
      "driver._simulate_full_path": 1,
      "native_context": 6,
      "prepare_global_slot": 8,
      "task._finish": 5,
      "validate_native_parent": 16
    }
  },
  {
    "passed": true,
    "revision_count": 18,
    "worker_calls": {
      "_apply": 6,
      "_context": 7,
      "_prepare_from_context": 3,
      "_transition_blockers": 8,
      "_transition_candidate": 1,
      "_validated_branch_revision_lineage_in_session": 9,
      "_validated_saved_revision_in_session": 139,
      "authenticate_children": 10,
      "driver._install_calendar_step": 3,
      "driver._install_prepared_step": 3,
      "driver._read_prepared_step": 5,
      "driver._simulate_full_path": 1,
      "native_context": 6,
      "prepare_global_slot": 8,
      "task._finish": 5,
      "validate_native_parent": 16
    }
  },
  {
    "passed": true,
    "revision_count": 18,
    "worker_calls": {
      "_apply": 6,
      "_context": 7,
      "_prepare_from_context": 3,
      "_transition_blockers": 8,
      "_transition_candidate": 1,
      "_validated_branch_revision_lineage_in_session": 9,
      "_validated_saved_revision_in_session": 139,
      "authenticate_children": 10,
      "driver._install_calendar_step": 3,
      "driver._install_prepared_step": 3,
      "driver._read_prepared_step": 5,
      "driver._simulate_full_path": 1,
      "native_context": 6,
      "prepare_global_slot": 8,
      "task._finish": 5,
      "validate_native_parent": 16
    }
  },
  {
    "passed": true,
    "revision_count": 18,
    "worker_calls": {
      "_apply": 6,
      "_context": 7,
      "_prepare_from_context": 3,
      "_transition_blockers": 8,
      "_transition_candidate": 1,
      "_validated_branch_revision_lineage_in_session": 9,
      "_validated_saved_revision_in_session": 139,
      "authenticate_children": 10,
      "driver._install_calendar_step": 3,
      "driver._install_prepared_step": 3,
      "driver._read_prepared_step": 5,
      "driver._simulate_full_path": 1,
      "native_context": 6,
      "prepare_global_slot": 8,
      "task._finish": 5,
      "validate_native_parent": 16
    }
  }
]
```
