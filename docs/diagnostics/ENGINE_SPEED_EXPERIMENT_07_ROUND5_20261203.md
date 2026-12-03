# Experiment 07 round 5 — accepted real profile, reject receipt batching

**Decision: reject H1 for the measured real Admin workload. DO NOT MERGE.**

Source commit 27d032f2479b836b66dc5f681670d713e4a26954; production source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989. [Run 47058213997](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47058213997), [job 144086855585](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47058213997/job/144086855585), completed success, all diagnostic steps passed. [Artifact 15696132099](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47058213997/artifacts/15696132099), ZIP SHA-256 17eeb14ce1059bc9b6843f54c77c2012701b7e9a661c64bce1539d7a5dd47339. Raw summary JSON from the successful log retained below (not a claim to have downloaded the ZIP).

## Input, commands, measurement

Linux AWS x86_64, Python 3.11.18, Fast CI locked deps, PYTHONHASHSEED=0, saved_v2, global fixture of 8 players and 2 parallel editions, fixed edition seed 891, two real next-slot children, manual Save per child, two manual confirmations and Week Transition, explicit Save and target week 5, 18 Saved revisions. Original harness generated fixture once, WAL checkpoint and SQLite quick_check passed, byte-identical scratch copy was used; original database/manifest hashes unchanged after profile. Existing worker call count reconciled to all 10 attribution records; no errors. One accepted run; no paired A/B and no cold restart. Reproduction:

    python scripts/profile_native_full_simulation_step.py --clock global --population 8 --root /tmp/exp07-input --prepare
    # fold WAL + quick_check as in pinned workflow
    python scripts/experiments/engine_speed_07_step_attribution.py --clock global --input /tmp/exp07-input --root /tmp/exp07-profile

Fixture SHA256 84549be05b6573be2917527c325e2f2a3f8439d0dda27bf4d2f7582cca6c73dd; manifest SHA256 c66a08e0a52aa3f586e182346d457cee2159af8734686d4902af2a9efa52f017. Source unchanged. Whole scenario wall 39.59494586 s and process CPU 35.89278177 s (fixture creation separate). Worker 10.307 s wall / 9.390 s thread CPU; 5 invocations; writer lock 6.827 s, 19 transactions; max RSS 685504 KiB (669.44 MiB); sampled peak 685748 KiB. No new speedup asserted.

Receipt verification: 10 calls; 20 offered child receipts; zero failures. Rounded inclusive worker timer 0.002 s / 10.307 s = 0.0194043%; precise inner caller timers sum 0.001435562 s (~0.01393% of worker wall), CPU 0.001402962 s. Even eliminating the entire rounded cost is far below the predeclared 5% threshold. Current explicit manual Save still prevents batching multiple worker children into one authorization. First round batch=1 also regressed. **Reject H1**, preserve full independent receipt checks. Long-history slope is not measured; no general claim for all Runs.

Next separate hypothesis H2: attribute duplicated preparation/validation within one authorized step, focusing on the actual 6 native_context calls (4.351 s inclusive) and 7 _context calls (4.101 s inclusive). These overlap; not additive or automatically removable. Use call-site and nested/self-time attribution; inspect current implementation and existing optimization ownership before designing candidate. Keep prewrite/postwrite trust boundaries, explicit Save and existing fallback. No new run for H1.

## Raw worker summary from successful log

```json
{
  "label": "exp07-attribution",
  "clock": "global",
  "passed": true,
  "production_source_tree": "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989",
  "uncommitted_source_changes": false,
  "python": "3.11.18",
  "platform": "Linux-7.0.0-1018-aws-x86_64-with-glibc2.43",
  "scenario_wall_seconds": 39.594945859999996,
  "scenario_process_cpu_seconds": 35.892781770999996,
  "process_rss_peak_kib_sampled": 685748,
  "process_maxrss_kib": 685504,
  "worker_invocations": 5,
  "worker_wall_seconds": 10.307,
  "worker_thread_cpu_seconds": 9.39,
  "worker_writer_lock_seconds": 6.827,
  "worker_writer_lock_transactions": 19,
  "worker_writer_lock_max_seconds": 1.985,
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
  },
  "worker_seconds": {
    "_apply": 1.346,
    "_context": 4.101,
    "_prepare_from_context": 0.129,
    "_transition_blockers": 0.812,
    "_transition_candidate": 0.117,
    "_validated_branch_revision_lineage_in_session": 0.484,
    "_validated_saved_revision_in_session": 0.363,
    "authenticate_children": 0.002,
    "driver._install_calendar_step": 5.057,
    "driver._install_prepared_step": 5.107,
    "driver._read_prepared_step": 3.256,
    "driver._simulate_full_path": 1.427,
    "native_context": 4.351,
    "prepare_global_slot": 0.033,
    "task._finish": 0.072,
    "validate_native_parent": 0.455
  },
  "history": {
    "tables": {
      "admin_actions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "adopted_tournament_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "authoritative_live_matches": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "authoritative_simulation_commands": "5f4a2ded2a3eda17145b2952489bde7d65f02e6515695746c01cc4e869b00644",
      "authoritative_week_transition_receipts": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "authoritative_world_events": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "authoritative_world_states": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "branch_checkpoints": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "branch_fork_commands": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "branch_revision_audit_events": "25d8d8038bd53ee3bf085cbb4642adc32211109a369925fee504ae780bced123",
      "branch_saved_revision_checkpoints": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "branch_saved_revisions": "3ddb669210f079d99cc1517a0ed00249af575f011ae891d9fd1090183908b859",
      "branch_simulation_commands": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "branch_states": "f8dcb2b250f19ea9a04179130d4feed5f5b3210b82f259cd545cbc280e8bcaa1",
      "branch_working_drafts": "fb1041a2df24bcfc896de55ace7033aaed96cbd64119b77271a16da673f94358",
      "calendar_player_sporting_checkpoints": "c2141c25b6c3bdee6f6cc52ed7f58a7221cc493810ba39b03046f08067ec8715",
      "calendar_standalone_matches": "3d1a899d2cce48e14189787a711e7c0ed189e60ba63dcdf9ee607b70202d8c45",
      "calendar_tour_authorities": "f12372a08c799b90a9f420714a9b8f15c9ea398ba3b3ee77c85289a2f64f7b89",
      "completed_event_metadata": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "completed_events": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "completed_tournament_inputs": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "completed_week_sporting_contexts": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "definitive_wild_card_assignment_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "finals_qualification": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "finals_results": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "full_simulation_execution_leases": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "full_simulation_tasks": "80057a66ef96df5da4c76b798ed8d7d8c4eb987b79643b1df88b7f9e98a24580",
      "initial_world_states": "be9ac03a2c7a10e53323f03737d0cd9ed39e3f3955e0cc9486bc1bf935e9b220",
      "legacy_simulation_run_mappings": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "live_match_alternative_paths": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "live_match_completed_alternatives": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "live_match_rally_commands": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "live_match_return_points": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "live_match_working_states": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "match_lab_sessions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "next_season_players": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "official_branch_selection_commands": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "official_ranking_candidates": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "official_ranking_commands": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "official_ranking_result_versions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "official_ranking_zero_versions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "owned_tournament_ranking_sources": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "player_health_admin_edit_receipts": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "player_health_week_states": "6a24e7d66e019f0dc32427a20b57814d8c3d6b0f674e0972c1c0ec0d0cf47a51",
      "player_lab_population_sessions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "player_lab_sessions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "player_lifecycle_week_states": "62c469bf1354cba415eb55e8b4f9a6b10e8eddeb6d1655cb997a0b2def6992a4",
      "player_season_transitions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "player_sporting_week_states": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "player_tour_entry_triggers": "821354d91539699c6a598cdd522497c0c81897b478ff3ec311ad1c248dff21dc",
      "published_official_rankings": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "race_snapshots": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "ranking_restore_checkpoints": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "ranking_snapshots": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "ranking_transition_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "resolved_application_validation_slots": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_branch_archive_receipts": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_branches": "d0bbe6e1f1ec2571bf20b3af36974205e694a18eee0e1ac0e568a8212f8d6a65",
      "run_calendar_extension_receipts": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_entry_decision_slot_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_follows": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_generated_player_provenance": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_generation_proposals": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_notification_states": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_package_application_receipts": "b9afacf9ab880d486ff4d4679afbcc340be95566344429bccaadf26dbfe065bf",
      "run_package_identity_allocators": "6842e5254999d6935b96c079f51cc7bb5fc6308512e11b018203dece5ab6e073",
      "run_package_states": "c434078d0f0fd343444a7c711100eb4a019df703a9247530180939b4cfe6680a",
      "run_prospects": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_saved_storage_formats": "ded76581aa91e4b68c3a0c9599020ef8d9d41b127b75e6c1072a1b453868511d",
      "run_talent_country_allocations": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_talent_plans": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_tournament_lab_draft_application_receipts": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "run_tournament_lab_drafts": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "runs": "11354bfc0c2294aea8a0f51e9c329ec1f46e5a1efe3695344d4bd517709aca99",
      "saved_revision_branch_commands": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "saved_revision_nodes": "e2652891b4b13b94d14d8c3cc8b5eb47162fbd9c7f022c0d43709ba918e71e7c",
      "season_closing_rankings": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "season_rollovers": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "season_state": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "simulation_event_groups": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "simulation_runs": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "simulation_slots": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "staged_calendar_ranking_result_versions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "staged_calendar_ranking_zero_versions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "standalone_match_workspaces": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_application_submission_authorities": "52ee27304978a1dec8cc9ab3dc170fa5af7505ba141f7e272f5942e576622836",
      "tournament_draw_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_draw_input_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_draw_process_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_draw_revisions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_entry_field_versions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_format_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_group_match_schedule_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_group_rules_policies": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_group_standings_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_group_tie_resolution_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_hybrid_knockout_bracket_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_hybrid_knockout_entrants_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_hybrid_ranking_policy_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_lab_sessions": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_pure_groups_ranking_policy_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_ranking_snapshot_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_topology_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "tournament_wild_card_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "week_simulation_schedules": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "week_tournament_lock_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "world_tour_finals_effective_participant_states": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "world_tour_finals_participant_selection_configurations": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "world_tour_finals_participant_selection_snapshots": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "world_tour_finals_race_configurations": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "world_tour_finals_race_snapshots": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "world_tour_finals_replacement_authorities": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "revision_count": 18,
    "revision_payload_bytes": 2618
  }
}
```

## Raw attribution summary from successful log

```json
{
  "clock": "global",
  "input_sha256": {
    "start.db": "84549be05b6573be2917527c325e2f2a3f8439d0dda27bf4d2f7582cca6c73dd",
    "input.json": "c66a08e0a52aa3f586e182346d457cee2159af8734686d4902af2a9efa52f017"
  },
  "production_source_tree": "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989",
  "worker_wall_s": 10.307,
  "worker_thread_cpu_s": 9.39,
  "worker_auth_wall_s_inclusive": 0.002,
  "worker_auth_calls": 10,
  "other_auth_calls": 0,
  "all_threads_by_caller": {
    "_plan_step": {
      "calls": 6,
      "failures": 0,
      "children_examined": 11,
      "wall_s": 0.0008472700000083933,
      "thread_cpu_s": 0.0008222089999999627
    },
    "_install_prepared_step": {
      "calls": 3,
      "failures": 0,
      "children_examined": 6,
      "wall_s": 0.0003709480000111398,
      "thread_cpu_s": 0.0003632410000002917
    },
    "_terminal": {
      "calls": 1,
      "failures": 0,
      "children_examined": 3,
      "wall_s": 0.00021734399999218112,
      "thread_cpu_s": 0.00021751199999897608
    }
  },
  "worker_auth_wall_fraction": 0.00019404288347724848
}
```
