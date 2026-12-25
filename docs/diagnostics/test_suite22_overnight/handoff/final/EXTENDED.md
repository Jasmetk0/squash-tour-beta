# Doplňková lokální sada na původním buuk

**Z 2 694 vybraných ID má 2 651 výsledek včetně teardown. Prošlo 2 619, selhalo 25 a 7 bylo přeskočeno. U 43 chybí závěr.** Jedno mělo pouze setup a 42 vůbec nezačalo. Tato sada není plný manuální gate. Její jednotlivé chyby zůstaly ve výsledcích i po pozdějších samostatných opravách či diagnostice.

Pracovní kopie byly izolované na `642e209574408af660c8c44713e6e6133812aad9`, Python 3.11.16, pytest 9.2.0, Linux, uzamčené závislosti, privátní HOME a TMPDIR. Kritické testy mají vlastní nezávislou matici. Z původních 7 859 výchozích položek zůstalo po vyloučení 5 159 kritických a šesti dlouhých sezon 2 694. Před filtrem rozdělujícím do místních skupin se kontroloval celý seřazený výběr pytest -m "not pr_critical and not long_season". [Strojový výsledek](extended.json.gz) obsahuje celou původní soupisku, ID podle skupin, každou zachycenou fázi a měření procesů s otisky. Členění používal jen dočasný diagnostický spouštěč mimo repozitář.

| Skupina | Vybráno | Prošlo | Selhalo | Přeskočeno | Bez závěru | Wall s | CPU s | Max KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API | 674 | 668 | 6 | 0 | 0 | 6681,011 | 5873,747 | 4105560 |
| Aplikace | 866 | 849 | 17 | 0 | 0 | 6341,349 | 5075,011 | 5518528 |
| Infrastruktura | 255 | 253 | 1 | 1 | 0 | 358,585 | 270,306 | 867604 |
| Ostatní | 733 | 727 | 0 | 6 | 0 | 267,945 | 222,705 | 471068 |
| Globální sloty | 28 | 28 | 0 | 0 | 0 | 3600,989 | 3352,747 | 3515440 |
| Tour a kalendář | 43 | 42 | 1 | 0 | 0 | 8734,790 | 6858,707 | 3056836 |
| Native a kratší Saved v2 | 63 | 52 | 0 | 0 | 11 | 15877,296 | 13708,902 | 5165040 |
| Native Full Simulation | 32 | 0 | 0 | 0 | 32 | — | — | — |

Čas a využití CPU různých skupin se překrývaly. Na konci API běhu detekoval ovladač nečekaný 889B konfigurační soubor. Výsledek proto není čistý ani po započtení šesti chyb testů. [Čtyři zápisy a reprodukce](review/api-isolation-isolation.json) rozlišují znečištění od šesti samostatných selhání. Žádné původní kariéry ani data se kvůli měření neměnily.

Skupina Native byla při uzávěrce 15. prosince ve 14:03:51 UTC vědomě ukončena po obou variantách porovnání archivů. Proces pytest vrátil kód 2. Příprava proběhla i pro `tests/api/test_native_season_archive_wide.py::test_two_closed_seasons_archive_compare_extend_and_restart[w6]`, výsledek testu chybí. Kontrola úplnosti správně odmítla 52/63 jako důkaz celé skupiny a nepokračovala do dalších 32 simulací. Latence odpovídají ukončené části. Časové limity testů nebyly změněny.

## Původní neúspěchy a přeskočení

Příčina, hranice reprodukce a další rozhodnutí jsou v [seznamu nálezů](ISSUES.md) a u [oddělených oprav](WIP.md). Tady je přesný seznam před změnami.

| Výsledek | Fáze | Sekundy | Node ID |
| --- | --- | ---: | --- |
| failed | call | 0,950 | `tests/api/test_simulation_api.py::test_create_product_branch_from_saved_revision_api` |
| failed | call | 1,703 | `tests/api/test_simulation_api.py::test_legacy_late_replacement_authoring_endpoints_are_retired` |
| failed | call | 3,117 | `tests/api/test_simulation_api.py::test_run_activity_endpoint_returns_compact_deterministic_feed` |
| failed | call | 4,134 | `tests/api/test_simulation_api.py::test_run_prospects_endpoint_is_read_only_and_filterable` |
| failed | call | 1,453 | `tests/api/test_visible_prospects_api.py::test_viewer_next_gen_uses_lifecycle_visibility_and_never_future_pregeneration` |
| failed | call | 1,532 | `tests/api/test_visible_prospects_api.py::test_viewer_next_gen_fails_closed_without_canonical_world_or_metadata` |
| failed | call | 0,002 | `tests/application/test_app_bootstrap.py::test_create_app_builds_runtime_on_startup_with_passed_database_url` |
| failed | call | 0,015 | `tests/application/test_app_bootstrap.py::test_module_level_app_runtime_built_only_when_lifespan_starts` |
| failed | call | 0,002 | `tests/application/test_app_bootstrap.py::test_lifespan_context_runs_startup_and_sets_runtime` |
| failed | call | 0,621 | `tests/application/test_authoritative_simulation_stabilization.py::test_terminal_walkover_closes_canonical_tournament_with_stage_points` |
| failed | call | 0,508 | `tests/application/test_authoritative_slot_matches.py::test_multi_event_chronology_blocker_has_no_authoritative_mutation` |
| failed | call | 0,573 | `tests/application/test_authoritative_slot_matches.py::test_multi_event_authority_is_canonical_across_registry_insertion_order` |
| failed | call | 5,259 | `tests/application/test_authoritative_slot_matches.py::test_same_adopted_event_is_branch_safe_and_legacy_registry_is_read_only` |
| failed | call | 0,965 | `tests/application/test_authoritative_slot_matches.py::test_two_real_owned_branches_keep_independent_slot_histories` |
| failed | call | 0,627 | `tests/application/test_authoritative_slot_matches.py::test_retry_conflict_exactly_once_branch_isolation_and_faults` |
| failed | call | 3,855 | `tests/application/test_authoritative_slot_matches.py::test_post_cutoff_walkover_commits_group_without_sporting_effects` |
| failed | call | 1566,190 | `tests/application/test_earth_world_package_run_integration.py::test_earth_package_survives_real_run_generation_weeks_reopen_and_forks[fifa_earth]` |
| failed | call | 855,155 | `tests/application/test_earth_world_package_run_integration.py::test_earth_package_survives_real_run_generation_weeks_reopen_and_forks[atp_earth]` |
| failed | call | 568,292 | `tests/application/test_lucky_loser_authoritative_close.py::test_real_qualification_lucky_loser_continues_to_canonical_tournament_close` |
| failed | call | 2,509 | `tests/application/test_multi_q_bye_end_to_end.py::test_multi_q_byes_promote_into_main_with_per_draw_point_unlocks` |
| failed | call | 3,780 | `tests/application/test_multi_q_end_to_end.py::test_four_q_sections_execute_into_main_and_close_with_additive_points` |
| failed | call | 0,392 | `tests/application/test_saved_revision_ranking_guard.py::test_restore_reserves_writer_before_first_state_read` |
| failed | call | 0,017 | `tests/application/test_season_closing_ranking_resolution.py::test_resolver_requires_published_world_head` |
| skipped | setup | 0,000 | `tests/infrastructure/test_process_measurement.py::test_windows_working_set_is_read_through_a_real_process_handle` |
| failed | call | 0,037 | `tests/infrastructure/test_ranking_revision_install.py::test_install_recapture_retry_and_original_command_replay` |
| skipped | call | 0,000 | `tests/experiment_gen2/test_gen2_hybrid_handoff.py::test_switch_at_recovery_save_and_full_replay` |
| skipped | setup | 0,000 | `tests/experiment_gen2/test_gen2_native_encoding.py::test_native_exact_shapes_and_numbers` |
| skipped | setup | 0,000 | `tests/experiment_gen2/test_gen2_native_encoding.py::test_native_declines_unsupported_values` |
| skipped | setup | 0,000 | `tests/experiment_gen2/test_gen2_native_encoding.py::test_native_no_shared_layout_or_statistics` |
| skipped | setup | 0,000 | `tests/experiment_gen2/test_gen2_native_encoding.py::test_native_recursion_limit_and_unicode_errors` |
| skipped | setup | 0,000 | `tests/experiment_gen2/test_gen2_native_encoding.py::test_native_matches_extreme_and_adjacent_values` |
| failed | call | 981,732 | `tests/api/test_calendar_tour_flow.py::test_configured_tour_two_weeks_real_matches_rankings_and_restart[52]` |

## Nedokončeno nebo nespouštěno

### Nedokončeno po setup

* `tests/api/test_native_season_archive_wide.py::test_two_closed_seasons_archive_compare_extend_and_restart[w6]`

### Nespouštěno v Native

* `tests/api/test_native_transition_initial_world_parse_once.py::test_native_transitions_parse_saved_initial_world_once_byte_identically[historical-policy]`
* `tests/api/test_native_transition_initial_world_parse_once.py::test_native_transitions_parse_saved_initial_world_once_byte_identically[v87]`
* `tests/api/test_native_two_editions_restart.py::test_two_sequential_editions_keep_results_and_rankings_after_restart`
* `tests/api/test_native_two_signed_seasons_live.py::test_two_real_tournaments_and_two_signed_seasons_after_cold_restarts`
* `tests/api/test_native_week_transition_performance.py::test_appended_checkpoint_hash_is_the_full_canonical_hash`
* `tests/api/test_native_week_transition_performance.py::test_appended_checkpoint_hash_never_extends_an_unproven_digest`
* `tests/api/test_native_week_transition_performance.py::test_appended_checkpoint_hash_falls_back_outside_its_exact_relation`
* `tests/api/test_saved_v2_long_seasons.py::test_saved_v2_phase_reports_child_exit_without_a_message`
* `tests/api/test_saved_v2_long_seasons.py::test_saved_v2_restore_recaptures_tour_with_the_authenticated_target`
* `tests/api/test_saved_v2_long_seasons.py::test_saved_v2_two_closed_seasons_save_restart_restore[w6]`

### Nespouštěno ve skupině Full Simulation

* `tests/api/test_native_full_simulation_appended_slot.py::test_worker_appended_slots_equal_the_complete_context_through_saves_and_restart`
* `tests/api/test_native_full_simulation_appended_slot.py::test_corrupt_worker_append_uses_the_complete_context_and_rolls_back`
* `tests/api/test_native_full_simulation_appended_slot.py::test_control_fences_are_never_treated_as_an_unproven_append[FullSimulationPauseRequested]`
* `tests/api/test_native_full_simulation_appended_slot.py::test_control_fences_are_never_treated_as_an_unproven_append[FullSimulationStopped]`
* `tests/api/test_native_full_simulation_appended_slot.py::test_control_fences_are_never_treated_as_an_unproven_append[FullSimulationTargetReached]`
* `tests/api/test_native_full_simulation_appended_slot.py::test_mutated_private_prefix_is_rejected_by_the_complete_hash`
* `tests/api/test_native_full_simulation_prepared_step.py::test_prepared_step_equals_original_path_bytes_with_half_the_authentication[original]`
* `tests/api/test_native_full_simulation_prepared_step.py::test_prepared_step_equals_original_path_bytes_with_half_the_authentication[fork]`
* `tests/api/test_native_full_simulation_prepared_step.py::test_prepared_step_equals_original_path_bytes_with_half_the_authentication[global]`
* `tests/api/test_native_full_simulation_prepared_step.py::test_native_context_reuses_the_current_checkpoint_fingerprint`
* `tests/api/test_native_full_simulation_prepared_step.py::test_commit_between_read_and_write_takes_the_original_path`
* `tests/api/test_native_full_simulation_prepared_step.py::test_prepared_child_requires_the_same_head_draft_and_parent_bytes[branch]`
* `tests/api/test_native_full_simulation_prepared_step.py::test_prepared_child_requires_the_same_head_draft_and_parent_bytes[draft]`
* `tests/api/test_native_full_simulation_prepared_step.py::test_prepared_child_requires_the_same_head_draft_and_parent_bytes[parent]`
* `tests/api/test_native_full_simulation_prepared_step.py::test_working_draft_change_between_phases_is_never_overwritten`
* `tests/api/test_native_full_simulation_prepared_step.py::test_pause_between_read_and_write_then_continue`
* `tests/api/test_native_full_simulation_prepared_step.py::test_fork_progress_reuses_only_exact_authenticated_inputs`
* `tests/api/test_native_full_simulation_prepared_step.py::test_original_progress_reuses_only_exact_tour_and_receipt_inputs`
* `tests/api/test_native_full_simulation_prepared_step.py::test_task_poll_uses_only_exact_checkpoint_bytes_after_worker_save`
* `tests/api/test_native_full_simulation_prepared_step.py::test_lease_expiry_between_read_and_write_writes_nothing`
* `tests/api/test_native_full_simulation_prepared_step.py::test_restart_after_committed_step_before_task_center_result`
* `tests/api/test_native_full_simulation_prepared_step.py::test_pending_child_from_original_path_recovers_by_exact_retry`
* `tests/api/test_native_full_simulation_prepared_step.py::test_bounded_heartbeat_deferral_never_skips_renewal`
* `tests/api/test_native_full_simulation_tasks.py::test_native_task_real_transition_save_target_restart_and_original_replay`
* `tests/api/test_native_full_simulation_tasks.py::test_native_task_reaches_real_final_closure_with_separate_approval_save_and_rollback`
* `tests/api/test_native_full_simulation_tasks.py::test_native_task_actual_match_points_all_weeks_and_real_season_rollover[short]`
* `tests/api/test_native_full_simulation_tasks.py::test_native_task_actual_match_points_all_weeks_and_real_season_rollover[w52]`
* `tests/api/test_native_full_simulation_tasks.py::test_native_task_actual_match_points_all_weeks_and_real_season_rollover[w61]`
* `tests/api/test_native_full_simulation_tasks.py::test_native_task_actual_match_points_all_weeks_and_real_season_rollover[w80]`
* `tests/api/test_native_full_simulation_tasks.py::test_native_child_rollback_commit_crash_exact_recovery_and_stale_concurrent_worker`
* `tests/api/test_native_full_simulation_tasks.py::test_native_season_review_and_safe_pause_survive_restart_without_automatic_approval`
* `tests/api/test_native_full_simulation_tasks.py::test_native_original_intent_survives_real_fork_horizon_save_and_independent_continuation`
