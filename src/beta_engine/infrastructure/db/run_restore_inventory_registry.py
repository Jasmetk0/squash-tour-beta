"""Closed physical ownership catalogue for the current Run schema.

Adding a persisted table/column requires an explicit inventory review. These are
not migration rules and do not authorise deletion or semantic replay.
"""

TABLE_COLUMNS = {
    "admin_actions": (
        "action_kind", "action_sequence", "event_id", "id", "payload_json", "run_id",
    ),
    "adopted_tournament_authorities": (
        "authority_fingerprint", "branch_id", "event_id", "package_json", "run_id",
        "week_ordinal",
    ),
    "authoritative_live_matches": (
        "authoritative_input_fingerprint", "authoritative_input_json", "branch_id",
        "effects_policy_json", "execution_command_fingerprint", "group_id", "match_id",
        "run_id", "slot_id", "week_ordinal",
    ),
    "authoritative_simulation_commands": (
        "branch_id", "command_id", "request_fingerprint", "result_json", "run_id",
        "status",
    ),
    "authoritative_week_transition_receipts": (
        "branch_id", "command_id", "request_fingerprint", "request_payload_json",
        "result_json", "run_id",
    ),
    "authoritative_world_events": (
        "branch_id", "command_id", "event_kind", "payload_json", "run_id",
        "week_ordinal",
    ),
    "authoritative_world_states": (
        "branch_id", "current_ordinal", "ranking_fingerprint", "run_id",
    ),
    "branch_checkpoints": (
        "branch_id", "branch_seed", "checkpoint_id", "command_boundary", "command_id",
        "command_kind", "config_fingerprint", "config_version", "content_hash",
        "content_hash_algorithm", "event_id", "event_sequence", "global_seed", "kind",
        "parent_checkpoint_id", "payload_json", "payload_schema_version", "run_id",
        "season", "seed_namespace_json", "sequence", "week", "world_fingerprint",
        "world_id",
    ),
    "branch_fork_commands": (
        "command_id", "created_at", "metadata_json", "product_run_id",
        "request_fingerprint", "result_branch_id", "result_checkpoint_id",
        "result_legacy_simulation_run_id", "source_branch_id", "source_checkpoint_id",
        "target_branch_id", "target_legacy_simulation_run_id",
    ),
    "branch_revision_audit_events": (
        "audit_event_id", "branch_id", "created_at", "event_kind", "payload_json",
        "run_id", "saved_revision_id",
    ),
    "branch_saved_revision_checkpoints": (
        "branch_id", "checkpoint_id", "content_hash", "content_hash_algorithm",
        "created_at", "draft_id", "draft_version", "kind", "restore_saved_revision_id",
        "run_id", "saved_revision_id", "target_saved_revision_id", "viewer_branch_id",
    ),
    "branch_saved_revisions": (
        "branch_id", "change_summary_json", "content_hash", "content_hash_algorithm",
        "created_at", "kind", "parent_revision_id", "payload_json",
        "payload_schema_version", "revision_id", "run_id", "sequence",
    ),
    "branch_simulation_commands": (
        "action_kind", "audit_reason", "branch_id", "command_id", "created_at",
        "expected_head_checkpoint_id", "legacy_simulation_run_id",
        "previous_head_checkpoint_id", "product_run_id", "request_fingerprint",
        "result_json", "resulting_head_checkpoint_id",
    ),
    "branch_states": (
        "branch_id", "current_event_id", "current_event_sequence", "current_season",
        "current_week", "head_checkpoint_id", "metadata_json", "run_id",
        "state_schema_version", "status",
    ),
    "branch_working_drafts": (
        "base_revision_id", "branch_id", "change_count", "changes_json", "draft_id",
        "draft_schema_version", "draft_version", "run_id", "status", "updated_at",
    ),
    "calendar_player_sporting_checkpoints": (
        "branch_id", "fingerprint", "payload_json", "run_id",
    ),
    "calendar_standalone_matches": (
        "branch_id", "command_id", "fingerprint", "match_id", "payload_json",
        "request_fingerprint", "run_id",
    ),
    "calendar_tour_authorities": (
        "branch_id", "fingerprint", "payload_json", "run_id",
    ),
    "completed_event_metadata": (
        "event_id", "id", "run_id", "season", "template_id", "tournament_result_json",
        "week",
    ),
    "completed_events": (
        "event_id", "event_sequence", "id", "run_id",
    ),
    "completed_tournament_inputs": (
        "event_id", "event_sequence", "id", "payload_json", "run_id",
    ),
    "completed_week_sporting_contexts": (
        "branch_id", "fingerprint", "payload_json", "run_id", "week_ordinal",
    ),
    "definitive_wild_card_assignment_authorities": (
        "assignment_id", "assignment_week_ordinal", "branch_id",
        "decision_slot_ordinal", "event_id", "fingerprint", "payload_json", "player_id",
        "run_id", "wildcard_index",
    ),
    "finals_qualification": (
        "id", "payload_json", "run_id", "season", "source_as_of_season",
        "source_as_of_week",
    ),
    "finals_results": (
        "event_id", "id", "payload_json", "run_id", "season", "source_as_of_season",
        "source_as_of_week",
    ),
    "full_simulation_execution_leases": (
        "branch_id", "command_id", "expires_at_unix", "lease_scope", "owner_token",
        "run_id",
    ),
    "full_simulation_tasks": (
        "branch_id", "parent_command_id", "payload_fingerprint", "payload_json",
        "run_id", "start_request_id", "task_id",
    ),
    "initial_world_states": (
        "branch_id", "fingerprint", "payload_json", "run_id",
    ),
    "legacy_simulation_run_mappings": (
        "mapping_kind", "metadata_json", "run_id", "simulation_run_id",
    ),
    "live_match_alternative_paths": (
        "alternative_id", "archived_games_a", "archived_games_b",
        "archived_rally_index", "archived_set_number", "branch_id", "group_id",
        "metadata_json", "return_point_id", "run_id", "slot_id", "state_fingerprint",
        "week_ordinal", "working_state_json",
    ),
    "live_match_completed_alternatives": (
        "alternative_id", "branch_id", "final_result_fingerprint", "final_result_json",
        "group_id", "metadata_json", "return_point_id", "run_id", "slot_id",
        "week_ordinal",
    ),
    "live_match_rally_commands": (
        "branch_id", "command_id", "group_id", "request_fingerprint", "response_json",
        "run_id", "slot_id", "week_ordinal",
    ),
    "live_match_return_points": (
        "branch_id", "created_from_games_a", "created_from_games_b",
        "created_from_rally_index", "created_from_set_number", "group_id", "kind",
        "metadata_json", "return_point_id", "run_id", "slot_id", "source_command_id",
        "state_fingerprint", "status", "week_ordinal", "working_state_json",
    ),
    "live_match_working_states": (
        "branch_id", "final_result_fingerprint", "final_result_json", "group_id",
        "match_id", "run_id", "slot_id", "state_fingerprint", "status", "week_ordinal",
        "working_input_fingerprint", "working_input_json", "working_state_json",
    ),
    "match_lab_sessions": (
        "display_name", "fingerprint", "payload_json", "session_id",
        "source_fingerprint", "source_kind", "source_reference", "version",
    ),
    "next_season_players": (
        "from_season", "id", "payload_json", "player_id", "run_id", "to_season",
    ),
    "official_branch_selection_commands": (
        "audit_reason", "command_id", "created_at",
        "expected_previous_official_branch_id", "product_run_id", "request_fingerprint",
        "result_official_branch_id", "result_previous_official_branch_id",
        "target_branch_id",
    ),
    "official_ranking_candidates": (
        "branch_id", "fingerprint", "payload_json", "run_id", "week_ordinal",
    ),
    "official_ranking_commands": (
        "branch_id", "command_id", "input_manifest_json", "input_manifest_version",
        "request_fingerprint", "request_payload_json", "run_id", "snapshot_fingerprint",
        "target_ordinal",
    ),
    "official_ranking_result_versions": (
        "branch_id", "edition_id", "effective_ordinal", "fingerprint", "payload_json",
        "player_id", "run_id",
    ),
    "official_ranking_zero_versions": (
        "branch_id", "effective_ordinal", "fingerprint", "payload_json", "run_id",
        "zero_id",
    ),
    "owned_tournament_ranking_sources": (
        "adopted_by_command_id", "branch_id", "edition_id", "event_id", "payload_json",
        "run_id", "source_fingerprint",
    ),
    "player_health_admin_edit_receipts": (
        "after_state_fingerprint", "before_state_fingerprint", "branch_id",
        "command_id", "created_at", "payload_json", "player_id", "request_fingerprint",
        "run_id", "week_ordinal",
    ),
    "player_health_week_states": (
        "branch_id", "fingerprint", "payload_json", "run_id", "week_ordinal",
    ),
    "player_lab_population_sessions": (
        "fingerprint", "payload_json", "session_id",
    ),
    "player_lab_sessions": (
        "fingerprint", "payload_json", "session_id",
    ),
    "player_lifecycle_week_states": (
        "branch_id", "fingerprint", "payload_json", "run_id", "week_ordinal",
    ),
    "player_season_transitions": (
        "from_season", "id", "payload_json", "player_id", "run_id", "to_season",
    ),
    "player_sporting_week_states": (
        "branch_id", "fingerprint", "payload_json", "run_id", "week_ordinal",
    ),
    "player_tour_entry_triggers": (
        "branch_id", "decision_slot_ordinal", "fingerprint", "payload_json",
        "player_id", "run_id", "trigger_week_ordinal",
    ),
    "published_official_rankings": (
        "branch_id", "payload_json", "run_id", "snapshot_fingerprint", "week_ordinal",
    ),
    "race_snapshots": (
        "as_of_season", "as_of_week", "id", "payload_json", "run_id", "snapshot_kind",
        "snapshot_sequence", "source_event_id",
    ),
    "ranking_restore_checkpoints": (
        "before_fingerprint", "before_payload_json", "branch_id", "command_id",
        "run_id", "target_fingerprint",
    ),
    "ranking_snapshots": (
        "as_of_season", "as_of_week", "id", "payload_json", "run_id", "snapshot_kind",
        "snapshot_sequence", "source_event_id",
    ),
    "ranking_transition_authorities": (
        "branch_id", "fingerprint", "payload_json", "run_id", "target_ordinal",
    ),
    "resolved_application_validation_slots": (
        "branch_id", "decision_slot_ordinal", "fingerprint", "payload_json", "run_id",
        "source_slot_fingerprint", "week_ordinal",
    ),
    "run_branch_archive_receipts": (
        "archive_digest", "audit_reason", "command_id", "created_at", "operator_label",
        "preview_fingerprint", "request_fingerprint", "result_json",
    ),
    "run_branches": (
        "branch_id", "branch_seed", "display_name", "forked_from_branch_id",
        "forked_from_checkpoint_id", "forked_from_saved_revision_id",
        "head_checkpoint_id", "legacy_simulation_run_id", "metadata_json", "read_only",
        "run_id", "saved_head_revision_id", "status",
    ),
    "run_calendar_extension_receipts": (
        "command_id", "created_at", "request_fingerprint", "result_json", "run_id",
    ),
    "run_entry_decision_slot_authorities": (
        "branch_id", "decision_slot_ordinal", "fingerprint", "payload_json", "run_id",
        "week_ordinal",
    ),
    "run_follows": (
        "alerts_enabled", "run_id", "subject_id", "subject_kind",
    ),
    "run_generated_player_provenance": (
        "country_code", "id", "is_top_band", "origin_override_id",
        "origin_quality_band", "origin_season", "origin_source_type", "override_id",
        "player_id", "quality_band", "run_id", "season", "source_type",
        "talent_seed_value", "talent_sequence",
    ),
    "run_generation_proposals": (
        "branch_id", "content_fingerprint", "draft_version", "label",
        "package_fingerprint", "payload_json", "preview_fingerprint", "proposal_id",
        "run_id", "saved_revision_id",
    ),
    "run_notification_states": (
        "branch_id", "notification_key", "run_id", "seen_item_count", "state",
    ),
    "run_package_application_receipts": (
        "branch_id", "command_id", "payload_json", "request_fingerprint",
        "result_fingerprint", "run_id",
    ),
    "run_package_identity_allocators": (
        "next_run_local_id", "run_id",
    ),
    "run_package_states": (
        "branch_id", "fingerprint", "payload_json", "run_id",
    ),
    "run_prospects": (
        "age", "birth_year", "birth_year_week", "calendar_year",
        "cohort_policy_version", "country_code", "country_name", "development_json",
        "development_seed", "display_name", "first_name", "id", "identity_seed",
        "last_name", "potential_json", "potential_seed", "profile_json", "profile_seed",
        "profile_version", "prospect_id", "run_id", "season_label", "season_start_year",
        "season_week", "short_name", "source_type", "status", "trait_json",
        "trait_seed", "world_id", "year_week",
    ),
    "run_saved_storage_formats": (
        "run_id", "storage_format",
    ),
    "run_talent_country_allocations": (
        "actual_band_counts_json", "bias_profile_json", "country_code", "dampener_json",
        "id", "planned_count", "quality_weights_json", "run_id", "season",
    ),
    "run_talent_plans": (
        "config_fingerprint", "config_version", "dataset_status", "id", "run_id",
        "season", "seed", "total_talents",
    ),
    "run_tournament_lab_draft_application_receipts": (
        "branch_id", "command_id", "payload_json", "request_fingerprint",
        "result_fingerprint", "run_id",
    ),
    "run_tournament_lab_drafts": (
        "branch_id", "candidate_fingerprint", "event_id", "fingerprint", "payload_json",
        "run_id", "source_preview_fingerprint", "source_scenario_fingerprint",
        "source_session_fingerprint", "source_session_id", "version",
    ),
    "runs": (
        "config_fingerprint", "config_version", "display_name", "global_seed",
        "metadata_json", "official_branch_id", "read_only", "run_id", "status",
        "storage_kind", "timeline_end_season", "timeline_start_season", "world_id",
        "world_package_fingerprint",
    ),
    "saved_revision_branch_commands": (
        "branch_id", "command_id", "request_fingerprint", "result_json", "run_id",
    ),
    "saved_revision_nodes": (
        "body", "digest", "run_id",
    ),
    "season_closing_rankings": (
        "branch_id", "completed_ordinal", "fingerprint", "payload_json", "run_id",
        "season_index",
    ),
    "season_rollovers": (
        "from_season", "id", "metadata_json", "run_id", "to_season",
        "transitioned_players",
    ),
    "season_state": (
        "active_tournament_json", "completed_event_ids_json", "next_event_index",
        "ordered_events_json", "race_snapshot_json", "ranking_snapshot_json", "run_id",
        "season",
    ),
    "simulation_event_groups": (
        "branch_id", "command_fingerprint", "group_id", "match_id",
        "match_input_fingerprint", "payload_json", "result_fingerprint", "run_id",
        "slot_id", "week_ordinal",
    ),
    "simulation_runs": (
        "config_fingerprint", "config_version", "parent_run_id", "run_id", "season",
        "seed", "source_rollover_from_season", "source_rollover_run_id",
        "source_rollover_to_season", "source_type", "world_generation_fingerprint",
        "world_id",
    ),
    "simulation_slots": (
        "branch_id", "payload_json", "plan_fingerprint", "run_id", "slot_id",
        "slot_ordinal", "slot_start_checkpoint_json", "slot_start_fingerprint",
        "status", "terminal_checkpoint_json", "week_ordinal",
    ),
    "staged_calendar_ranking_result_versions": (
        "branch_id", "edition_id", "effective_ordinal", "fingerprint", "payload_json",
        "player_id", "run_id", "saved_head_revision_id",
    ),
    "staged_calendar_ranking_zero_versions": (
        "branch_id", "effective_ordinal", "fingerprint", "payload_json", "run_id",
        "saved_head_revision_id", "zero_id",
    ),
    "standalone_match_workspaces": (
        "branch_id", "fingerprint", "payload_json", "run_id", "version",
    ),
    "tournament_application_submission_authorities": (
        "application_id", "branch_id", "decision_slot_ordinal", "event_id",
        "fingerprint", "payload_json", "player_id", "run_id", "submission_week_ordinal",
    ),
    "tournament_draw_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "draw_input_fingerprint",
        "event_id", "payload_json", "request_fingerprint", "run_id",
    ),
    "tournament_draw_input_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "entry_field_fingerprint",
        "event_id", "field_sequence", "payload_json", "ranking_authority_fingerprint",
        "request_fingerprint", "run_id",
    ),
    "tournament_draw_process_authorities": (
        "authority_fingerprint", "branch_id", "command_id",
        "draw_authority_fingerprint", "event_id", "payload_json", "request_fingerprint",
        "run_id",
    ),
    "tournament_draw_revisions": (
        "branch_id", "command_id", "event_id", "payload_json",
        "predecessor_draw_fingerprint", "request_fingerprint", "revision_fingerprint",
        "run_id", "sequence", "successor_draw_fingerprint",
    ),
    "tournament_entry_field_versions": (
        "applications_fingerprint", "applications_json", "branch_id", "command_id",
        "event_id", "field_fingerprint", "payload_json", "predecessor_fingerprint",
        "ranking_authority_fingerprint", "request_fingerprint", "run_id", "sequence",
    ),
    "tournament_format_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "entry_field_fingerprint",
        "event_id", "group_rules_policy_fingerprint", "payload_json",
        "request_fingerprint", "run_id",
    ),
    "tournament_group_match_schedule_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "event_id",
        "format_authority_fingerprint", "payload_json", "request_fingerprint", "run_id",
        "topology_authority_fingerprint",
    ),
    "tournament_group_rules_policies": (
        "authority_fingerprint", "branch_id", "command_id",
        "effective_from_season_index", "payload_json", "run_id",
    ),
    "tournament_group_standings_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "event_id",
        "group_match_schedule_fingerprint", "group_rules_policy_fingerprint",
        "payload_json", "request_fingerprint", "run_id",
    ),
    "tournament_group_tie_resolution_authorities": (
        "authority_fingerprint", "branch_id", "case_fingerprint", "command_id",
        "event_id", "group_match_schedule_fingerprint", "payload_json",
        "request_fingerprint", "run_id",
    ),
    "tournament_hybrid_knockout_bracket_authorities": (
        "authority_fingerprint", "branch_id", "command_id",
        "entrants_authority_fingerprint", "event_id", "payload_json",
        "request_fingerprint", "run_id", "terminal_match_id",
    ),
    "tournament_hybrid_knockout_entrants_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "event_id",
        "group_standings_authority_fingerprint", "payload_json", "request_fingerprint",
        "run_id", "topology_authority_fingerprint",
    ),
    "tournament_hybrid_ranking_policy_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "event_id", "payload_json",
        "request_fingerprint", "run_id",
    ),
    "tournament_lab_sessions": (
        "display_name", "fingerprint", "payload_json", "session_id",
        "source_fingerprint", "source_kind", "source_reference", "version",
    ),
    "tournament_pure_groups_ranking_policy_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "event_id", "payload_json",
        "request_fingerprint", "run_id",
    ),
    "tournament_ranking_snapshot_authorities": (
        "adopted_by_command_id", "authority_fingerprint", "branch_id", "event_id",
        "payload_json", "ranking_snapshot_fingerprint", "ranking_week_ordinal",
        "run_id",
    ),
    "tournament_topology_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "entry_field_fingerprint",
        "event_id", "format_authority_fingerprint", "payload_json",
        "request_fingerprint", "run_id",
    ),
    "tournament_wild_card_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "entry_field_fingerprint",
        "event_id", "field_sequence", "payload_json", "request_fingerprint", "run_id",
    ),
    "week_simulation_schedules": (
        "branch_id", "payload_json", "request_fingerprint", "request_id", "run_id",
        "schedule_fingerprint", "week_ordinal",
    ),
    "week_tournament_lock_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "payload_json",
        "request_fingerprint", "run_id", "week_ordinal",
    ),
    "world_tour_finals_effective_participant_states": (
        "branch_id", "command_id", "finals_event_id", "id", "payload_json",
        "predecessor_fingerprint", "run_id", "sequence", "state_fingerprint",
        "target_season_index",
    ),
    "world_tour_finals_participant_selection_configurations": (
        "adopted_by_command_id", "branch_id", "configuration_fingerprint",
        "payload_json", "race_snapshot_fingerprint", "run_id", "target_season_index",
    ),
    "world_tour_finals_participant_selection_snapshots": (
        "branch_id", "configuration_fingerprint", "payload_json",
        "race_snapshot_fingerprint", "run_id", "snapshot_fingerprint",
        "target_season_index",
    ),
    "world_tour_finals_race_configurations": (
        "adopted_by_command_id", "branch_id", "configuration_fingerprint",
        "payload_json", "run_id", "target_season_index",
    ),
    "world_tour_finals_race_snapshots": (
        "branch_id", "configuration_fingerprint", "cutoff_week_ordinal",
        "input_fingerprint", "payload_json", "run_id", "snapshot_fingerprint",
        "target_season_index",
    ),
    "world_tour_finals_replacement_authorities": (
        "authority_fingerprint", "branch_id", "command_id", "finals_event_id", "id",
        "payload_json", "predecessor_fingerprint", "run_id", "sequence",
        "target_season_index", "vacancy_id",
    ),
}

TABLE_SCOPES = {
    "admin_actions": "legacy",
    "adopted_tournament_authorities": "run_id",
    "authoritative_live_matches": "run_id",
    "authoritative_simulation_commands": "run_id",
    "authoritative_week_transition_receipts": "run_id",
    "authoritative_world_events": "run_id",
    "authoritative_world_states": "run_id",
    "branch_checkpoints": "run_id",
    "branch_fork_commands": "product_run_id",
    "branch_revision_audit_events": "run_id",
    "branch_saved_revision_checkpoints": "run_id",
    "branch_saved_revisions": "run_id",
    "branch_simulation_commands": "product_run_id",
    "branch_states": "run_id",
    "branch_working_drafts": "run_id",
    "calendar_player_sporting_checkpoints": "run_id",
    "calendar_standalone_matches": "run_id",
    "calendar_tour_authorities": "run_id",
    "completed_event_metadata": "legacy",
    "completed_events": "legacy",
    "completed_tournament_inputs": "legacy",
    "completed_week_sporting_contexts": "run_id",
    "definitive_wild_card_assignment_authorities": "run_id",
    "finals_qualification": "legacy",
    "finals_results": "legacy",
    "full_simulation_execution_leases": "global",
    "full_simulation_tasks": "run_id",
    "initial_world_states": "run_id",
    "legacy_simulation_run_mappings": "legacy_mapping",
    "live_match_alternative_paths": "run_id",
    "live_match_completed_alternatives": "run_id",
    "live_match_rally_commands": "run_id",
    "live_match_return_points": "run_id",
    "live_match_working_states": "run_id",
    "match_lab_sessions": "global",
    "next_season_players": "legacy",
    "official_branch_selection_commands": "product_run_id",
    "official_ranking_candidates": "run_id",
    "official_ranking_commands": "run_id",
    "official_ranking_result_versions": "run_id",
    "official_ranking_zero_versions": "run_id",
    "owned_tournament_ranking_sources": "run_id",
    "player_health_admin_edit_receipts": "run_id",
    "player_health_week_states": "run_id",
    "player_lab_population_sessions": "global",
    "player_lab_sessions": "global",
    "player_lifecycle_week_states": "run_id",
    "player_season_transitions": "legacy",
    "player_sporting_week_states": "run_id",
    "player_tour_entry_triggers": "run_id",
    "published_official_rankings": "run_id",
    "race_snapshots": "legacy",
    "ranking_restore_checkpoints": "run_id",
    "ranking_snapshots": "legacy",
    "ranking_transition_authorities": "run_id",
    "resolved_application_validation_slots": "run_id",
    "run_branch_archive_receipts": "archive_receipt",
    "run_branches": "run_id",
    "run_calendar_extension_receipts": "run_id",
    "run_entry_decision_slot_authorities": "run_id",
    "run_follows": "run_id",
    "run_generated_player_provenance": "legacy",
    "run_generation_proposals": "run_id",
    "run_notification_states": "run_id",
    "run_package_application_receipts": "run_id",
    "run_package_identity_allocators": "run_id",
    "run_package_states": "run_id",
    "run_prospects": "mixed",
    "run_saved_storage_formats": "run_id",
    "run_talent_country_allocations": "legacy",
    "run_talent_plans": "legacy",
    "run_tournament_lab_draft_application_receipts": "run_id",
    "run_tournament_lab_drafts": "run_id",
    "runs": "run_id",
    "saved_revision_branch_commands": "run_id",
    "saved_revision_nodes": "run_id",
    "season_closing_rankings": "run_id",
    "season_rollovers": "legacy",
    "season_state": "legacy",
    "simulation_event_groups": "run_id",
    "simulation_runs": "legacy_graph",
    "simulation_slots": "run_id",
    "staged_calendar_ranking_result_versions": "run_id",
    "staged_calendar_ranking_zero_versions": "run_id",
    "standalone_match_workspaces": "run_id",
    "tournament_application_submission_authorities": "run_id",
    "tournament_draw_authorities": "run_id",
    "tournament_draw_input_authorities": "run_id",
    "tournament_draw_process_authorities": "run_id",
    "tournament_draw_revisions": "run_id",
    "tournament_entry_field_versions": "run_id",
    "tournament_format_authorities": "run_id",
    "tournament_group_match_schedule_authorities": "run_id",
    "tournament_group_rules_policies": "run_id",
    "tournament_group_standings_authorities": "run_id",
    "tournament_group_tie_resolution_authorities": "run_id",
    "tournament_hybrid_knockout_bracket_authorities": "run_id",
    "tournament_hybrid_knockout_entrants_authorities": "run_id",
    "tournament_hybrid_ranking_policy_authorities": "run_id",
    "tournament_lab_sessions": "global",
    "tournament_pure_groups_ranking_policy_authorities": "run_id",
    "tournament_ranking_snapshot_authorities": "run_id",
    "tournament_topology_authorities": "run_id",
    "tournament_wild_card_authorities": "run_id",
    "week_simulation_schedules": "run_id",
    "week_tournament_lock_authorities": "run_id",
    "world_tour_finals_effective_participant_states": "run_id",
    "world_tour_finals_participant_selection_configurations": "run_id",
    "world_tour_finals_participant_selection_snapshots": "run_id",
    "world_tour_finals_race_configurations": "run_id",
    "world_tour_finals_race_snapshots": "run_id",
    "world_tour_finals_replacement_authorities": "run_id",
}

# Foreign keys are deliberately absent from much of the production schema.
# These names are a closed list of actual typed references, not a JSON search.
BRANCH_REFERENCES = frozenset({
    "branch_id", "official_branch_id", "forked_from_branch_id",
    "viewer_branch_id", "source_branch_id", "target_branch_id",
    "result_branch_id", "expected_previous_official_branch_id",
    "result_previous_official_branch_id", "result_official_branch_id",
})
SAVED_REFERENCES = frozenset({
    "saved_head_revision_id", "forked_from_saved_revision_id",
    "parent_revision_id", "base_revision_id", "saved_revision_id",
    "target_saved_revision_id", "restore_saved_revision_id",
})
CHECKPOINT_REFERENCES = frozenset({
    "head_checkpoint_id", "forked_from_checkpoint_id", "parent_checkpoint_id",
    "source_checkpoint_id", "result_checkpoint_id", "expected_head_checkpoint_id",
    "previous_head_checkpoint_id", "resulting_head_checkpoint_id",
})
LEGACY_REFERENCES = frozenset({
    "legacy_simulation_run_id", "target_legacy_simulation_run_id",
    "result_legacy_simulation_run_id",
})
PRESERVED_GLOBAL_TABLES = frozenset({
    "match_lab_sessions", "player_lab_sessions",
    "player_lab_population_sessions", "tournament_lab_sessions",
})
