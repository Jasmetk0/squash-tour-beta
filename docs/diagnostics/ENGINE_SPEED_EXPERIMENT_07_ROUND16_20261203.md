# Experiment 07 round 16 — 32-player A/B accepted; independent production review recommended

**H2b recommended for independent narrow production review; this experiment remains DO NOT MERGE.**

Run [47064233583](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47064233583), job 144106988626 SUCCESS, [artifact 15699011862](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47064233583/artifacts/15699011862), ZIP SHA-256 a98f2301fffc455c8741655b45fdbafddf66900ddf0723c73c4b4f55e4107f65. Measured commit 6fd5de841017d1be95594b9e7c739697ea434d1f; source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989. Linux Azure x86_64, Python 3.11.18, locked Fast CI dependencies, saved_v2, PYTHONHASHSEED=0. Same immutable 32-player fixture for separate audit and A1 B1 B2 A2, 2 four-player editions, 2 next-slot children, manually confirmed results, explicit Saves, Week Transition to W5, 18 Saved revisions. Actual cold player-count assertions passed for all four. This increases population not match count. Reproduce in full checkout: bash scripts/experiments/engine_speed_07_checkpoint_scale.sh /tmp/exp07-scale-32. No changes to src. B uses exact one-call runtime patch from round 8.

Audit 38 supplied fingerprints and blocker outputs matched originals, negative owner-drift passed. All four A/B histories equal (normalized table digests; timestamps/task heartbeat fields treated as documented by original harness), cold inspection hashes exactly identical, SQLite quick_check passed, independent Python process reopened saved state. All five reports passed, same call counts and 18 Saved revisions. See round 13 for prior targeted safety regression: 15/15 tests, 75 candidate invocations, zero missing fingerprint, 1332 repeated SQLAlchemy deprecation warnings. Neither this run nor regression is full-project acceptance.

## Measured effects, median of two per side

| Metric | A 32 | B 32 | change | 8-player paired change (round 9) |
|---|---:|---:|---:|---:|
| Worker wall s | 10.1685 | 9.5305 | -6.274% | -5.512% |
| Worker thread CPU s | 9.2005 | 8.5505 | -7.065% | -5.578% |
| Native context inclusive s | 4.428 | 3.7305 | -15.752% | -18.885% |
| Transition blockers inclusive s | 0.631 | 0.005 | -99.208% | -99.191% |
| Writer lock s | 6.3695 | 6.0285 | -5.354% | -3.785% |
| Scenario wall s | 39.213836 | 38.637539 | -1.470% | -1.175% |
| Scenario process CPU s | 35.847767 | 35.298368 | -1.533% | -0.248% |
| Peak RSS KiB | 680218 | 681926 | +0.251% | +0.527% |

A1/B1/B2/A2 worker wall 10.055/9.656/9.405/10.282 s. Both B faster than both A in each population sample; full sequence also separated in 32-player sample. No extrapolation to long-season throughput or large-player scaling; fixed number of matches and history revisions; different runner instances, two samples per side, inclusive timings overlap, diagnostic overhead. Small RSS increase measured; no claimed memory improvement. 8-player and 32-player baseline absolute times are not comparable across runner instances.

## Handoff — exact change, not experimental branch merge

H1 receipt batching rejected for current workload; H2a terminal fallback confirmed but deferred (once per task, trust-boundary complexity); H2b positive on both fixtures and targeted real regression. Recommend supervisor consider separate production PR based on current buuk after checking overlap with concurrent optimizations. Only change non-fork _native_context in src/beta_engine/application/native_full_simulation.py: pass the already available cp_fingerprint to the existing _transition_blockers argument _checkpoint_fingerprint. No new cache, no bypass of source authentication, no extra permissions, no batching across Save. Do not copy runtime monkeypatch, experimental workflow or this branch. Before production acceptance re-read current Master, AGENTS/test policy and source; confirm exact same ownership/lifetime and no newer changes. Add targeted focused regression to assert correct checkpoint fingerprint reuse at actual native caller, negative owner-drift and unchanged result; run applicable native tests on production candidate and full required CI. New paired measurements on current target tree if changed. No claim of production approval. Next experiment step if continued: investigate separate recurring within-operation costs, not repeat H2b unless integration supervisor needs evidence. Keep Draft DO NOT MERGE.

## Raw comparison
```json
{
  "cold_hashes": {
    "A1": "dcfb0470f387e310510abc7594f8e0b042e2e0cf1e0a5a42ddae8e659f27b4f4",
    "A2": "dcfb0470f387e310510abc7594f8e0b042e2e0cf1e0a5a42ddae8e659f27b4f4",
    "B1": "dcfb0470f387e310510abc7594f8e0b042e2e0cf1e0a5a42ddae8e659f27b4f4",
    "B2": "dcfb0470f387e310510abc7594f8e0b042e2e0cf1e0a5a42ddae8e659f27b4f4"
  },
  "cold_inspection_equal": true,
  "history_equal": true,
  "history_mismatches": {},
  "input_sha256": {
    "input.json": "46dedfd11fc2e3e5570d993007b9072c66e5b58c56f0c9a14b147ada3adb3e6e",
    "start.db": "9d4e3e8910f07e24839a0f017de155f22b7f7c0040ca64a02c755fd707b0dadc"
  },
  "medians": {
    "native_context_s": {
      "A": 4.428,
      "B": 3.7305,
      "change_pct": -15.752032520325198
    },
    "process_maxrss_kib": {
      "A": 680218,
      "B": 681926,
      "change_pct": 0.25109597217363167
    },
    "scenario_process_cpu_seconds": {
      "A": 35.84776735,
      "B": 35.298368313,
      "change_pct": -1.5325892729550983
    },
    "scenario_wall_seconds": {
      "A": 39.213835708999994,
      "B": 38.63753897000001,
      "change_pct": -1.469626035250915
    },
    "transition_blockers_s": {
      "A": 0.631,
      "B": 0.005,
      "change_pct": -99.20760697305863
    },
    "worker_thread_cpu_seconds": {
      "A": 9.2005,
      "B": 8.5505,
      "change_pct": -7.0648334329656
    },
    "worker_wall_seconds": {
      "A": 10.1685,
      "B": 9.5305,
      "change_pct": -6.274278408811529
    },
    "worker_writer_lock_seconds": {
      "A": 6.3695,
      "B": 6.0285,
      "change_pct": -5.353638433158025
    }
  },
  "metrics": {
    "A1": {
      "native_context_s": 4.263,
      "process_maxrss_kib": 685024,
      "scenario_process_cpu_seconds": 35.438591650000006,
      "scenario_wall_seconds": 38.91613646600001,
      "transition_blockers_s": 0.392,
      "worker_thread_cpu_seconds": 9.084,
      "worker_wall_seconds": 10.055,
      "worker_writer_lock_seconds": 6.327
    },
    "A2": {
      "native_context_s": 4.593,
      "process_maxrss_kib": 675412,
      "scenario_process_cpu_seconds": 36.25694305,
      "scenario_wall_seconds": 39.51153495199998,
      "transition_blockers_s": 0.87,
      "worker_thread_cpu_seconds": 9.317,
      "worker_wall_seconds": 10.282,
      "worker_writer_lock_seconds": 6.412
    },
    "B1": {
      "native_context_s": 3.763,
      "process_maxrss_kib": 679292,
      "scenario_process_cpu_seconds": 35.348661756999995,
      "scenario_wall_seconds": 38.62582221400001,
      "transition_blockers_s": 0.005,
      "worker_thread_cpu_seconds": 8.649,
      "worker_wall_seconds": 9.656,
      "worker_writer_lock_seconds": 6.11
    },
    "B2": {
      "native_context_s": 3.698,
      "process_maxrss_kib": 684560,
      "scenario_process_cpu_seconds": 35.248074869,
      "scenario_wall_seconds": 38.64925572600001,
      "transition_blockers_s": 0.005,
      "worker_thread_cpu_seconds": 8.452,
      "worker_wall_seconds": 9.405,
      "worker_writer_lock_seconds": 5.947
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
## Worker calls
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
