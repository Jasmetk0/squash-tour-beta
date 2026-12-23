# Gen II overnight result — 23 December 2026

**HOLD; no merge.** Source tree `ae7f73098186bfb709db4db2ce9c1b5c27e51ef3`, corrected baseline #2388 `f932444adb0aa80e31c272b871f0e6847b1c1861`. All results below are actual Actions output, not extrapolated. Original [coordination ledger](./GEN2_COORDINATION_CHECKPOINT_2026_12_22.md).

## Full regression — non-long suite

| Metric | Baseline | Shared candidate |
|---|---:|---:|
| Collected / assigned exactly once | 10594 | 10902 |
| Passed | 10526 | 10771 |
| Failed | 31 | 23 |
| Skipped | 37 | 108 |

[Candidate](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51192451818) and [baseline](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51193977542) both passed exact partition coverage verification. 19 matching failed node IDs, 4 candidate-only failed node IDs, 12 baseline-only failed node IDs. Not a complete clean pass: different total collections; 108 skips include compiler-dependent cases and explicit browser gates, not successes. Separate native-mode tests: compiled verification 1096 pass / 2 fail / 1 skip, Python fallback 1096 / 2 / 1, experimental verify 1094 / 4 / 1. Two extra experimental failures occur where verification requires compiled model encoder in Python fallback subprocess, investigate context rather than silently relaxing verify.

### Candidate-only failures (not all confirmed new engine defects)

- `tests/api/test_gen2_native_entry_lifecycle.py::test_ai_turn_pro_and_retirement_survive_native_season_boundary`
- `tests/api/test_gen2_native_initial_wild_cards.py::test_initial_wc_and_real_reserve_release_are_native_and_replayable[P-2030-GER-0010-False-False]`
- `tests/api/test_fax_native_following.py::test_native_following_editions`
- `tests/api/test_gen2_native_slot_order.py::test_native_slot_batch_and_reverse_match_order_have_same_sporting_outcome`

Three native lifecycle/entry/slot cases involve changed player eligibility or generated outcomes; compare fixed legacy and new RNG, do not assume any fixture update is correct. FAX following timeout also reproduced on direct #2387 (before joint integration). Common failing native validation has a different failure (baseline Saved state comparison; candidate Turn Pro conflict), so same node ID is not proof of same cause.

### Baseline-only failures (absent from candidate failure list)

- `tests/application/test_authoritative_slot_matches.py::test_multi_event_chronology_blocker_has_no_authoritative_mutation`
- `tests/application/test_authoritative_slot_matches.py::test_multi_event_authority_is_canonical_across_registry_insertion_order`
- `tests/application/test_authoritative_slot_matches.py::test_same_adopted_event_is_branch_safe_and_legacy_registry_is_read_only`
- `tests/application/test_authoritative_slot_matches.py::test_two_real_owned_branches_keep_independent_slot_histories`
- `tests/application/test_authoritative_slot_matches.py::test_retry_conflict_exactly_once_branch_isolation_and_faults`
- `tests/application/test_authoritative_slot_matches.py::test_post_cutoff_walkover_commits_group_without_sporting_effects`
- `tests/application/test_authoritative_simulation_stabilization.py::test_terminal_walkover_closes_canonical_tournament_with_stage_points`
- `tests/application/test_app_bootstrap.py::test_create_app_does_not_build_runtime_during_construction`
- `tests/application/test_app_bootstrap.py::test_create_app_builds_runtime_on_startup_with_passed_database_url`
- `tests/application/test_app_bootstrap.py::test_module_level_app_runtime_built_only_when_lifespan_starts`
- `tests/application/test_app_bootstrap.py::test_lifespan_context_runs_startup_and_sets_runtime`
- `tests/infrastructure/test_ranking_revision_install.py::test_install_recapture_retry_and_original_command_replay`

### Common failing node IDs

- `tests/api/test_visible_prospects_api.py::test_viewer_next_gen_uses_lifecycle_visibility_and_never_future_pregeneration`
- `tests/api/test_visible_prospects_api.py::test_viewer_next_gen_fails_closed_without_canonical_world_or_metadata`
- `tests/application/test_lucky_loser_authoritative_close.py::test_real_qualification_lucky_loser_continues_to_canonical_tournament_close`
- `tests/application/test_multi_q_bye_end_to_end.py::test_multi_q_byes_promote_into_main_with_per_draw_point_unlocks`
- `tests/experiment_gen2/test_fax_setup_opening_frame.py::test_reviewed_opening_is_an_atomic_inert_child_and_replays_read_only`
- `tests/api/test_gen2_managed_profiles.py::test_preserves_previous_admission_hash_and_plays_second_managed_draw`
- `tests/api/test_gen2_manual_checkpoint.py::test_existing_checkpoint_restores_exact_legacy_and_v2_no_tour_careers`
- `tests/application/test_saved_revision_ranking_guard.py::test_restore_reserves_writer_before_first_state_read`
- `tests/api/test_gen2_native_validation.py::test_generated_native_main_rolls_season_after_fork_and_save_crash`
- `tests/application/test_season_closing_ranking_resolution.py::test_resolver_requires_published_world_head`
- `tests/api/test_gen2_manual_saved_history_portability.py::test_existing_transport_reconstructs_clean_manual_restore_but_refuses_multi_branch`
- `tests/application/test_multi_q_end_to_end.py::test_four_q_sections_execute_into_main_and_close_with_additive_points`
- `tests/api/test_fax_native_seven.py::test_native_seven_editions`
- `tests/api/test_simulation_api.py::test_create_product_branch_from_saved_revision_api`
- `tests/api/test_simulation_api.py::test_legacy_late_replacement_authoring_endpoints_are_retired`
- `tests/api/test_simulation_api.py::test_run_activity_endpoint_returns_compact_deterministic_feed`
- `tests/api/test_simulation_api.py::test_run_prospects_endpoint_is_read_only_and_filterable`
- `tests/tools/test_bench_fax_v03_native_runner.py::test_runner_native_finals_saved_resume_and_nonmutating_restore`
- `tests/tools/test_bench_fax_v03_native_runner.py::test_runner_two_finals_season_resume_and_exact_saved_totals`

Frontend: 429 test files, **4340 tests passed**, production build passed. W52, W61, W80 two-season HTTP/SQLite archive extension/restart tests all completed successfully (53m16s, 54m16s, 80m44s respectively, different runners). Remaining 3 long_season tests all passed (2h23m41s total on own runner). Note these are not the 1040 FAX workload. Native hybrid Linux x64 and ARM64, real Chromium managed Viewer and historical 80-edition structural gap audit passed. The old 80-edition structural audit does not certify 80 played editions.

## FAX v0.3 — 1,040 players; completed run data

[Original performance run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194203175), read-only [aggregate evidence readback](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51282481501). [Endurance artifact](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194203175/artifacts/17610891514), [flag-pair artifact](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194203175/artifacts/17605851557). Source SHA above; generated seed 2030001. v2-S2 all experimental flags off, approved native RNG, target ordinal 183. Reached end, 1201 saved command operations, 150 ordinary + 2 Finals confirmed, 10486 ordinary + 30 Finals matches, 10516 total. Full replay **not complete**: aggregate was written after measured simulation, checkpoint audit, Cold Reopen and isolated Restore; subsequent no-anchor full replay exceeded 8 GiB process-tree guard (sampled peak 8199.96 MiB). No retained career artifact, only aggregate metrics; no claim of complete acceptance.

| Season | Observed weeks | Played matches including Finals | Confirmed editions | Simulation wall sec | Command CPU sec |
|---|---:|---:|---:|---:|---:|
| S0 (preparation) | 61 | 0 | 0 | 43.8870 | 42.5872 |
| S1 | 61 | 5258 | 76 | 1327.3465 | 1271.3507 |
| S2 | 61 | 5258 | 76 | 1986.0696 | 1919.8436 |

Total wall 3856.4707 s (includes creation, recovery, checkpoint audit, restore; **excludes later killed full replay**), CPU 3875.0087 s, preview 1100.8208 s, execute 1944.8717 s, save 197.1123 s; main-process peak RSS 6723.53 MiB before full replay; sampled tree peak 8199.96 MiB including failed Replay attempt, do not conflate. SQLite 1,893,879,808 bytes (1806.14 MiB) post-checkpoint, WAL 10,501,912 bytes before and 0 after. Cold Reopen 135.8574 s, audit_checkpoint 13.7693 s, Restore 185.9048 s. S2 wall ~49.6% above S1 within same run. Full ordinary/Finals counts exact at both season boundaries. No trustworthy full-season A/B speedup: baseline harness API was incompatible (missing _verify_saved_recovery), our test infrastructure bug. Repair baseline adapter without changing measured source, compare same workload & RNG in one runner. Never divide the new S1 duration by another runner's old duration.

### Controlled same-runner W14 flags A/B (legacy RNG, identical Saved identity)

222 commands, 1493 matches, exact state/receipt-equivalent full observed digest, same runner; flag bundle off vs on. Single A/B, SQLite calibration drift flagged (33.19% wall / 21.27% CPU), do not overstate I/O changes or extrapolate full season.

| Metric | Off | On |
|---|---:|---:|
| S1 weeks 1–14 wall | 295.9035 s | 243.1692 s |
| Total wall | 416.4865 s | 361.7695 s |
| Total CPU | 423.2703 s | 369.3519 s |
| Preview | 93.9826 s | 75.8137 s |
| Execute | 196.8044 s | 157.9961 s |
| Save | 28.7398 s | 28.5436 s |
| Draw | 38.9644 s | 9.1207 s |
| Peak process-tree RSS (sampled) | 5218.04 MiB | 3082.34 MiB |
| Cold Reopen | 24.3359 s | 27.8555 s |
| Audit checkpoint | 2.9422 s | 3.0213 s |
| Restore | 6.2456 s | 6.4841 s |
| SQLite after checkpoint | 273.19 MiB | 273.19 MiB |

17.82% lower sporting segment wall, 13.14% lower inclusive wall, 40.93% lower sampled tree RSS. Some recovery metrics slower; keep switches off by default. Need independently identify switches and prove full-season and replay under memory guard.

## Determinism and merge gates

[Windows/Linux direct model](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194380037): all 21 observed boundaries, no differences. [Windows byte-level read-only comparison](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194762065): both standalone RNG change and joint candidate failed DB byte-integrity assertion after successful sports/lineage/audit. This predates joint optimization composition, cause unknown; the optional WAL probe did not appear in executed output, so no assertion about WAL reason. Reproduce in controlled checkpoints, verify read-only semantics, never weaken this test.

Direct #2387: 42 of 44 completed workflows green, 2 red. Of original #2383 supplementary list, 32/33 green; FAX Reference Preparation (following and seven cases timed out). Saved v2 W52/W61/W80 and Native Saved Writer A-B now green. [Fast CI Final](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599793) red because required owning browser evidence `claude-native-readers-acceptance.yml` reported pending while all applicable child jobs were successful. Verify correct owning workflow and receipt before retrying only failed gate. #2388 Fast CI Final green but full combined check still held. #2387/#2388/#2385 all open, unmerged at observation.

## Next priorities

1. Correct baseline harness API before performance comparisons; preserve exact old source and use matching workload.
2. Memory: isolate full replay of long career; split audit/recovery residency and bounded lifetime rather than delete match history. Reproduce Windows read-only DB byte integrity using exact OS and genuine probe.
3. Diagnose 4 candidate-only failing cases and common critical native defects; confirm prior baseline-only cases individually where needed; identify genuinely retired Gen I contracts, never discard simply to green CI.
4. Address FAX readiness timeouts and Fast CI owning browser evidence; additional checks after fixes, no blanket rerun of already-green long jobs.
5. Keep integration HOLD; no merge, no default performance flag change, no population calibration before shared correctness.
