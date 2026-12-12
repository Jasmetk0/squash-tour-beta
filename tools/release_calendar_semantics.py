"""Pinned partial calendar-semantic contracts; selections are not runtime results."""
from __future__ import annotations

MATH_TESTS = (
    "test_all_week_round_trips_and_season_boundary[calendar0-2035-last_year_week0-first_next0]",
    "test_all_week_round_trips_and_season_boundary[calendar1-2035/2036-last_year_week1-first_next1]",
    "test_all_week_round_trips_and_season_boundary[calendar2-2000/2001-last_year_week2-first_next2]",
    "test_all_week_round_trips_and_season_boundary[calendar3-2080/2081-last_year_week3-first_next3]",
    "test_fax_legacy_read_semantics_without_retagging_historical_payloads",
    "test_explicit_defaults_and_metadata_round_trip",
    "test_extension_only_changes_the_end_and_old_week_positions",
    "test_invalid_calendar_rejected[kwargs0]",
    "test_invalid_calendar_rejected[kwargs1]",
    "test_invalid_calendar_rejected[kwargs2]",
    "test_invalid_calendar_rejected[kwargs3]",
    "test_invalid_calendar_rejected[kwargs4]",
    "test_invalid_calendar_rejected[kwargs5]",
    "test_invalid_calendar_rejected[kwargs6]",
    "test_invalid_calendar_rejected[kwargs7]",
    "test_invalid_calendar_rejected[kwargs8]",
    "test_invalid_calendar_rejected[kwargs9]",
    "test_invalid_calendar_rejected[kwargs10]",
    "test_invalid_calendar_rejected[kwargs11]",
    "test_explicit_malformed_or_unversioned_metadata_never_defaults[None]",
    "test_explicit_malformed_or_unversioned_metadata_never_defaults[metadata1]",
    "test_explicit_malformed_or_unversioned_metadata_never_defaults[metadata2]",
    "test_explicit_malformed_or_unversioned_metadata_never_defaults[metadata3]",
    "test_explicit_malformed_or_unversioned_metadata_never_defaults[metadata4]",
    "test_explicit_malformed_or_unversioned_metadata_never_defaults[metadata5]",
    "test_invalid_positions_rejected_instead_of_wrap_or_clamp",
    "test_run_scoped_week_targets_cross_calendar_and_season_boundaries[calendar0-start0-1-expected0]",
    "test_run_scoped_week_targets_cross_calendar_and_season_boundaries[calendar1-start1-1-expected1]",
    "test_run_scoped_week_targets_cross_calendar_and_season_boundaries[calendar2-start2-1-expected2]",
    "test_run_scoped_week_targets_cross_calendar_and_season_boundaries[calendar3-start3-1-expected3]",
    "test_run_scoped_week_targets_cross_calendar_and_season_boundaries[calendar4-start4-1-expected4]",
    "test_run_scoped_week_targets_cross_calendar_and_season_boundaries[calendar5-start5-1-expected5]",
    "test_run_scoped_ordinal_horizon_is_strict_not_modulo",
)

AGE_TESTS = (
    "test_year_units_birthday_boundary_and_run_offset_do_not_scale_age[1-1]",
    "test_year_units_birthday_boundary_and_run_offset_do_not_scale_age[7-3]",
    "test_year_units_birthday_boundary_and_run_offset_do_not_scale_age[52-1]",
    "test_year_units_birthday_boundary_and_run_offset_do_not_scale_age[52-35]",
    "test_year_units_birthday_boundary_and_run_offset_do_not_scale_age[61-37]",
    "test_year_units_birthday_boundary_and_run_offset_do_not_scale_age[80-80]",
    "test_fifteenth_birthday_keeps_birth_identity_and_maps_through_requested_offset[52-1]",
    "test_fifteenth_birthday_keeps_birth_identity_and_maps_through_requested_offset[52-35]",
    "test_fifteenth_birthday_keeps_birth_identity_and_maps_through_requested_offset[61-37]",
    "test_fifteenth_birthday_keeps_birth_identity_and_maps_through_requested_offset[80-80]",
    "test_explicit_earth_clock_rejects_old_out_of_range_birthday_without_conversion",
    "test_invalid_year_scale_is_rejected_at_all_age_and_identity_entrypoints[0]",
    "test_invalid_year_scale_is_rejected_at_all_age_and_identity_entrypoints[-1]",
    "test_invalid_year_scale_is_rejected_at_all_age_and_identity_entrypoints[True]",
    "test_invalid_year_scale_is_rejected_at_all_age_and_identity_entrypoints[52.0]",
    "test_invalid_year_scale_is_rejected_at_all_age_and_identity_entrypoints[52]",
    "test_synthesized_identity_stays_deterministic_and_in_its_original_scale",
    "test_missing_scale_retains_legacy_fax_age_and_week_meaning",
)

DEVELOPMENT_TESTS = (
    "test_annual_exposure_is_inverse_W_and_weekly_recovery_is_not_rescaled",
    "test_development_reads_terminal_form_before_regression_and_is_seed_reproducible",
    "test_age_uses_actual_birth_week_and_fraction_of_Run_year",
)

RANKING_TESTS = (
    "test_W_expiry_across_season_and_exact_boundary[52]",
    "test_W_expiry_across_season_and_exact_boundary[61]",
    "test_W_expiry_across_season_and_exact_boundary[80]",
    "test_disciplinary_zero_reduces_bestN_and_expires_in_real_weeks",
    "test_tour_entry_is_next_week_only_and_retired_are_hidden",
)

CREATION_TESTS = (
    "test_real_custom_calendar_create_save_fork_and_runtime_restart[1]",
    "test_real_custom_calendar_create_save_fork_and_runtime_restart[35]",
    "test_pure_creation_preview_end_year_and_count_are_equivalent_without_writes",
    "test_invalid_calendar_requests_never_silently_fall_back_or_create_a_run",
    "test_name_only_creation_stays_default_fax_and_same_clock_is_supported",
)

TARGET_PREVIEW_TESTS = (
    "test_fax_http_preview_maps_year_rollover_and_next_season_without_writes",
    "test_http_read_only_future_w52_calendar_is_valid_math_but_not_executable[calendar0-52-1-expected0]",
    "test_http_read_only_future_w52_calendar_is_valid_math_but_not_executable[calendar1-18-1-expected1]",
    "test_http_read_only_future_w52_calendar_is_valid_math_but_not_executable[calendar2-52-1-expected2]",
    "test_legacy_absent_calendar_and_tampered_current_metadata_fail_closed",
)

AUTHORITY_TESTS = (
    "test_verified_calendar_projection_still_binds_all_actual_saved_bytes[whitespace]",
    "test_verified_calendar_projection_still_binds_all_actual_saved_bytes[payload]",
    "test_verified_calendar_projection_still_binds_all_actual_saved_bytes[change-summary]",
    "test_verified_calendar_projection_still_binds_all_actual_saved_bytes[declared-hash]",
    "test_verified_calendar_projection_still_binds_all_actual_saved_bytes[rehash-clock]",
    "test_verified_calendar_projection_still_binds_all_actual_saved_bytes[rehash-identity]",
    "test_saved_run_calendar_is_read_with_verified_hash_and_no_writes",
    "test_history_absence_and_broken_explicit_metadata_are_distinct",
)

WEEKLY_TESTS = (
    "test_real_sporting_weeks_consume_terminal_state_then_drive_new_matches_and_restore[clock0]",
    "test_real_sporting_weeks_consume_terminal_state_then_drive_new_matches_and_restore[clock1]",
)

EXPIRY_TESTS = (
    "test_w52_w80_signed_as_of_standings_replay_expiry_restart_restore[clock0]",
    "test_w52_w80_signed_as_of_standings_replay_expiry_restart_restore[clock1]",
)

BIRTH_TESTS = (
    "test_native_birth_week_is_atomic_signed_and_recoverable[earth]",
    "test_native_birth_week_is_atomic_signed_and_recoverable[fax]",
    "test_native_birth_week_is_atomic_signed_and_recoverable[extended]",
    "test_native_birth_week_is_atomic_signed_and_recoverable[short_year]",
)

COMMON_CONFIGURATION = {
    "source_of_fixture_policy": "exact pinned selected tests and imported helper sources",
    "original_api_restart": "not_exercised",
    "os_process_restart": "not_exercised_by_these_semantic_components",
    "assertion_evidence": "executed pinned pytest assertions; not captured HTTP response transcripts",
    "scope": "partial calendar semantics; component success does not close the complete requirement",
}

SEMANTIC_CONTRACTS = {
    "semantic-math": {
        "source": "tests/domain/calendar/test_run_calendar.py",
        "tests": MATH_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_pure_domain_run_calendar_contracts",
            "transport": "none; pure domain only",
            "roundtrip_calendars": [
                {
                    "weeks_per_year": 52,
                    "season_start_year_week": 1,
                    "start_year": 2035,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 52,
                    "season_start_year_week": 35,
                    "start_year": 2035,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 61,
                    "season_start_year_week": 37,
                    "start_year": 2000,
                    "season_count": 50,
                },
                {
                    "weeks_per_year": 7,
                    "season_start_year_week": 3,
                    "start_year": 2080,
                    "season_count": 2,
                },
            ],
            "assertion_scope": [
                "every week roundtrips for the four declared calendars and exact season boundaries",
                "explicit Earth/FAX defaults, metadata roundtrip and immutable horizon extension",
                "invalid scales, offsets, types, schemas and explicit malformed metadata rejected",
                "calendar-year and season rollover, strict ordinals and no modulo or clamping",
                "absent historical metadata retains read-only legacy FAX semantics",
            ],
            "limitations": ["No W80 complete roundtrip case is selected from this module."],
            "retained_sqlite_counts": {},
        },
    },
    "semantic-age": {
        "source": "tests/domain/calendar/test_player_age_calendar_units.py",
        "tests": AGE_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_pure_domain_age_and_birth_identity_contracts",
            "transport": "none; pure domain only",
            "year_unit_clocks": [[1, 1], [7, 3], [52, 1], [52, 35], [61, 37], [80, 80]],
            "birthday_clocks": [[52, 1], [52, 35], [61, 37], [80, 80]],
            "clock_fields": ["weeks_per_year", "season_start_year_week"],
            "year_unit_start_year": 2030,
            "year_unit_season_count": 2,
            "birthday_start_year": 2029,
            "birthday_season_count": 3,
            "assertion_scope": [
                "age and elapsed whole years do not scale with W or season offset",
                "exact fifteenth birthday preserves birth identity through the Run offset",
                "legacy FAX birthday 61 is rejected under explicit W52 rather than converted",
                "invalid year scales rejected and synthesized birth weeks deterministic",
                "omitted scale preserves legacy FAX age and week interpretation",
            ],
            "retained_sqlite_counts": {},
        },
    },
    "semantic-development": {
        "source": "tests/domain/test_calendar_sporting_week.py",
        "tests": DEVELOPMENT_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_pure_domain_development_with_controlled_roll_contracts",
            "transport": "none; pure domain only",
            "annual_exposure_widths": [1, 52, 61, 80],
            "fractional_age_widths": [52, 61, 80],
            "calendar_basis": "offset equals W; start_year 2030; season_count 2",
            "players": 4,
            "rng_instrumentation": [
                "annual exposure case replaces kernel._roll with a recorded modulus and result 0",
                "causal ordering case replaces kernel._roll with fixed result 10200",
            ],
            "assertion_scope": [
                "annual expected opportunities use exactly 1/W exposure",
                "weekly form recovery, match sharpness and fatigue are not rescaled with W",
                "growth reads terminal form before regression and rejects future or missing context",
                "fractional age advances by exactly 1/W with unchanged potential identity",
            ],
            "limitations": [
                "Controlled roll assertions do not prove an unmodified RNG runtime or a full season simulation.",
            ],
            "retained_sqlite_counts": {},
        },
    },
    "semantic-ranking": {
        "source": "tests/domain/test_calendar_official_ranking.py",
        "tests": RANKING_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_pure_domain_official_ranking_time_contracts",
            "transport": "none; pure domain only",
            "expiry_calendars": [
                {
                    "weeks_per_year": 52,
                    "season_start_year_week": 1,
                    "start_year": 2030,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 61,
                    "season_start_year_week": 37,
                    "start_year": 2030,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 80,
                    "season_start_year_week": 37,
                    "start_year": 2030,
                    "season_count": 3,
                },
            ],
            "fixed_disciplinary_zero": {
                "calendar": {
                    "weeks_per_year": 52,
                    "season_start_year_week": 1,
                    "start_year": 2030,
                    "season_count": 3,
                },
                "duration_weeks": 2,
            },
            "fixed_entry": {
                "calendar": {
                    "weeks_per_year": 80,
                    "season_start_year_week": 1,
                    "start_year": 2030,
                    "season_count": 2,
                },
                "delay_weeks": 1,
            },
            "assertion_scope": [
                "result validity expires at exactly W elapsed weeks across season boundaries",
                "disciplinary zero lasts two actual weeks and reduces Best N only while active",
                "Tour entry takes effect next week and retired players remain excluded",
            ],
            "retained_sqlite_counts": {},
        },
    },
    "semantic-creation": {
        "source": "tests/api/test_run_calendar_creation_api.py",
        "tests": CREATION_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_http_sqlite_new_run_calendar_contracts",
            "transport": "real loopback HTTP and file SQLite",
            "original_api_restart": "only the two custom-calendar cases reopen an application/repository/thread and SQLite",
            "custom_calendars": [
                {
                    "weeks_per_year": 52,
                    "season_start_year_week": 1,
                    "start_year": 2030,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 52,
                    "season_start_year_week": 35,
                    "start_year": 2030,
                    "season_count": 3,
                },
            ],
            "default_calendar": {
                "weeks_per_year": 61,
                "season_start_year_week": 37,
                "start_year": 2000,
                "season_count": 50,
            },
            "invalid_requests_in_single_case": 13,
            "source_mutation": "normal public creation and explicit Save; no rewritten historical Saved fixtures",
            "assertion_scope": [
                "public W52 creation persists explicit clocks through Save, fork and runtime reopen",
                "end-year and season-count previews agree without writes; explicit creation follows",
                "invalid requests return 422 and duplicate names cannot mutate or partially create Runs",
                "name-only creation retains the current default FAX clock",
            ],
            "limitations": [
                "Creation and planning assertions do not establish native W52 Full Simulation readiness.",
            ],
            "retained_sqlite_counts": {
                "custom-clock.db": 2,
                "preview.db": 1,
                "invalid.db": 1,
                "default.db": 1,
            },
        },
    },
    "semantic-target-preview": {
        "source": "tests/api/test_run_calendar_target_preview_api.py",
        "tests": TARGET_PREVIEW_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_http_sqlite_calendar_planning_contracts",
            "transport": "real loopback HTTP and file SQLite",
            "original_api_restart": "only the FAX case reopens an application/repository/thread and SQLite",
            "fax_calendar": {
                "weeks_per_year": 61,
                "season_start_year_week": 37,
                "start_year": 2000,
                "season_count": 50,
            },
            "w52_targets": [
                {
                    "calendar": {
                        "weeks_per_year": 52,
                        "season_start_year_week": 1,
                        "start_year": 2030,
                        "season_count": 3,
                    },
                    "from_season_week": 52,
                    "advance_weeks": 1,
                    "target_year": 2031,
                    "target_year_week": 1,
                },
                {
                    "calendar": {
                        "weeks_per_year": 52,
                        "season_start_year_week": 35,
                        "start_year": 2030,
                        "season_count": 3,
                    },
                    "from_season_week": 18,
                    "advance_weeks": 1,
                    "target_year": 2031,
                    "target_year_week": 1,
                },
                {
                    "calendar": {
                        "weeks_per_year": 52,
                        "season_start_year_week": 35,
                        "start_year": 2030,
                        "season_count": 3,
                    },
                    "from_season_week": 52,
                    "advance_weeks": 1,
                    "target_year": 2031,
                    "target_year_week": 35,
                },
            ],
            "signed_fixture_edits": "W52 and absent-legacy cases directly change disposable Run/Saved metadata and recompute the Saved hash",
            "assertion_scope": [
                "FAX target planning maps Year and Season rollover without rewriting Saved content",
                "horizon, invalid position and foreign Branch requests fail closed",
                "W52 target math remains planning-only and is not accepted as executable Full Simulation",
                "absent legacy metadata differs from explicit null, unknown schema and invalid JSON",
            ],
            "limitations": [
                "Rehashed disposable fixtures are planning/compatibility evidence, not public import or migration proof.",
            ],
            "retained_sqlite_counts": {
                "fax-targets.db": 1,
                "w52-targets.db": 3,
                "legacy-targets.db": 1,
            },
        },
    },
    "semantic-authority": {
        "source": "tests/application/test_run_calendar_read_authority.py",
        "tests": AUTHORITY_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_application_repository_file_sqlite_calendar_authority",
            "transport": "direct production services/repository and SQLite; no HTTP",
            "default_calendar": {
                "weeks_per_year": 61,
                "season_start_year_week": 37,
                "start_year": 2000,
                "season_count": 50,
            },
            "fixed_identities": {
                "run_id": "run-1",
                "branch_id": "branch-1",
                "revision_id": "revision-1",
                "draft_id": "draft-1",
            },
            "hash_instrumentation": "wrapper counts calls and invokes the original production Saved content-hash function",
            "signed_fixture_edits": "absent legacy fixture changes disposable Run/Saved metadata and recomputes the Saved hash",
            "assertion_scope": [
                "Saved calendar reads retain authoritative content and verified historical hashes",
                "changed whitespace revalidates through the original hash and remains semantically equal",
                "payload, summary, declared hash, rehashed clock or identity damage fails closed",
                "current Run metadata cannot override an incompatible immutable Saved head",
                "absent legacy metadata differs from malformed explicit metadata and bad Saved hashes",
            ],
            "excluded_cases": ["stubbed Full Simulation preview-position case is not selected"],
            "retained_sqlite_counts": {
                "calendar-authority.db": 8,
            },
        },
    },
    "semantic-weekly": {
        "source": "tests/api/test_calendar_sporting_week_flow.py",
        "tests": WEEKLY_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
            "tests/api/test_player_generation_calendar_gate.py",
            "tests/api/test_calendar_initial_world_adoption.py",
            "tests/application/test_run_package_review_acceptance.py",
            "tests/api/test_calendar_sporting_horizon_extension.py",
            "tests/api/test_calendar_knockout_awards_flow.py",
            "tests/api/test_calendar_signed_knockout_standings_flow.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_http_sqlite_sporting_week_exhibition_contracts",
            "transport": "real loopback HTTP, file SQLite and actual MatchEngine",
            "original_api_restart": "new application/repository/thread and SQLite reopen in each case",
            "calendars": [
                {
                    "weeks_per_year": 52,
                    "season_start_year_week": 52,
                    "start_year": 2030,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 80,
                    "season_start_year_week": 80,
                    "start_year": 2100,
                    "season_count": 3,
                },
            ],
            "players": 8,
            "weekly_seed": 431,
            "extended_season_count": 4,
            "sporting_scope": "sporting_only_exhibition_timeline",
            "assertion_scope": [
                "weekly development consumes actual terminal match state before recovery and new matches",
                "read-only preview, confirmation, rollback and concurrent exact retry are preserved",
                "explicit Save, materialized history, replay and restore survive runtime reopen",
                "weekly history rejects tampering and later weeks use the explicit extended horizon",
            ],
            "negative_instrumentation": "original checkpoint replacement runs before an injected failure; the hook is restored before successful execution",
            "limitations": [
                "Sparse exhibition weeks do not establish full native Tour or whole-season sporting completion.",
            ],
            "retained_sqlite_counts": {
                "weekly.db": 2,
            },
        },
    },
    "semantic-expiry": {
        "source": "tests/api/test_calendar_signed_knockout_standings_flow.py",
        "tests": EXPIRY_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
            "tests/api/test_calendar_knockout_awards_flow.py",
            "tests/api/test_player_generation_calendar_gate.py",
            "tests/api/test_calendar_initial_world_adoption.py",
            "tests/application/test_run_package_review_acceptance.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_http_sqlite_saved_signed_knockout_standings",
            "transport": "real loopback HTTP, file SQLite and actual knockout MatchEngine",
            "original_api_restart": "new application/repository/thread and SQLite reopen in each case",
            "calendars": [
                {
                    "weeks_per_year": 52,
                    "season_start_year_week": 1,
                    "start_year": 2030,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 80,
                    "season_start_year_week": 37,
                    "start_year": 2100,
                    "season_count": 3,
                },
            ],
            "players": 4,
            "awarded_main_points": [100, 60, 30, 30],
            "expiration_week_exclusive": {
                "season_index": 1,
                "week": 2,
            },
            "publication_status": "not_official_no_week_transition",
            "official_ready": False,
            "assertion_scope": [
                "real Signed awards remain counted before W and expire at the exact exclusive boundary",
                "expired as-of totals change while historical awarded points and Saved hashes remain unchanged",
                "obsolete or untrusted Saved heads, invalid positions and out-of-horizon requests are rejected",
                "runtime reopen preserves the same standings and restore retains genuine historical hashes",
            ],
            "limitations": ["Signed as-of standings are not Official publication or an actual Week Transition."],
            "retained_sqlite_counts": {
                "signed-standings.sqlite": 2,
            },
        },
    },
    "semantic-birth": {
        "source": "tests/api/test_calendar_native_birth_week_execution.py",
        "tests": BIRTH_TESTS,
        "helpers": (
            "tests/support/fax_reference.py",
            "tests/api/test_player_generation_calendar_gate.py",
            "tests/api/test_calendar_initial_world_adoption.py",
            "tests/application/test_run_package_review_acceptance.py",
            "tests/api/test_calendar_sporting_horizon_extension.py",
            "tests/api/test_calendar_knockout_awards_flow.py",
            "tests/api/test_calendar_signed_knockout_standings_flow.py",
            "tests/api/test_admin_player_health_api.py",
            "tests/application/test_calendar_native_prospect_intake.py",
            "tests/application/test_prospect_persistence.py",
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_http_sqlite_native_birth_with_seeded_prospect",
            "transport": "real loopback HTTP and file SQLite with production native transition",
            "original_api_restart": "new application/repository/thread and SQLite reopen in each case",
            "calendars": [
                {
                    "weeks_per_year": 52,
                    "season_start_year_week": 1,
                    "start_year": 2030,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 61,
                    "season_start_year_week": 37,
                    "start_year": 2030,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 80,
                    "season_start_year_week": 80,
                    "start_year": 2030,
                    "season_count": 3,
                },
                {
                    "weeks_per_year": 2,
                    "season_start_year_week": 2,
                    "start_year": 2030,
                    "season_count": 3,
                },
            ],
            "players_before": 8,
            "players_after": 9,
            "prospect_id": "born-native-15",
            "fixture_preparation": "source_at constructs an exact fifteenth-birthday record; repository upsert precedes real HTTP prospect-source Save",
            "targets": {
                "earth": {
                    "season_index": 0,
                    "week": 3,
                },
                "fax": {
                    "season_index": 0,
                    "week": 3,
                },
                "extended": {
                    "season_index": 0,
                    "week": 3,
                },
                "short_year": {
                    "season_index": 1,
                    "week": 1,
                },
            },
            "w80_horizons": {
                "initial": 3,
                "before_birth": 5,
                "after_birth": 6,
            },
            "assertion_scope": [
                "native admission, development, health, lifecycle, ranking and Saved publication are atomic",
                "FAX exercises six rollback seams and W52 rejects tampered native authority",
                "Viewer stays on Saved state until explicit Save; exact retries remain idempotent",
                "runtime reopen, historical restore and later continuation preserve the birth",
                "W80 horizon extensions preserve frozen Saved content and explicit continuation",
            ],
            "negative_instrumentation": "fault hooks and temporary authority corruption are restored before positive continuation",
            "limitations": [
                "The supplied prospect is explicitly seeded; this does not prove ordinary cohort generation, a reference season, Chromium or an OS-process restart.",
            ],
            "retained_sqlite_counts": {
                "native-week.db": 4,
            },
        },
    },
}


# Existing ATP source projections remain read-only planning evidence.
_ATP_SOURCE = "config/reference_packages/atp_tour_1990_2026"
SEMANTIC_CONTRACTS.update({
    "semantic-projection": {
        "source": "tests/application/test_atp_qualification_week_projection.py",
        "tests": (
            *(
                "test_source_window_maps_to_w5_with_the_actual_run_offset[" + suffix + "]"
                for suffix in (
                    "rotterdam-1-2025-0-5", "rotterdam-37-2024-0-21",
                    "dallas-1-2025-0-5", "dallas-37-2024-0-21",
                )
            ),
            "test_outside_horizon_never_becomes_a_clipped_phase",
            "test_partial_window_and_iso_week_53_remain_explicit_conflicts",
            "test_no_proportional_calendar_conversion[61]",
            "test_no_proportional_calendar_conversion[80]",
        ),
        "helpers": (
            "tests/support/fax_reference.py",
            _ATP_SOURCE + "/squash_sporting_profiles_v1.json",
        ),
        "configuration": {
            "fixture_scope": "existing_versioned_ATP_source_projection_contracts",
            "transport": "direct production projection; no HTTP, SQLite or sport",
            "original_api_restart": "not_exercised",
            "retained_sqlite_counts": {},
            "assertion_evidence": "executed pinned assertions; not captured HTTP transcripts",
            "source_package": "atp_squash_sporting_profiles, version 6",
            "selected_series": ["rotterdam", "dallas"],
            "source_window": ["2025-02-01", "2025-02-02"],
            "scope": (
                "W52 offsets 1 and 37; horizon exclusion without clipping; "
                "partial windows and ISO week 53 conflicts; W61/W80 reject "
                "proportional conversion. No package confirm or sports readiness."
            ),
        },
    },
    "semantic-import-preview": {
        "source": "tests/api/test_atp_saved_run_week_preview_api.py",
        "tests": (
            "test_previewer_rejects_wrong_saved_clock_scope_and_invalid_selected_year",
        ),
        "helpers": (
            "tests/support/fax_reference.py",
            "tests/api/test_simulation_api.py",
            "tests/support/world_packages.py",
            _ATP_SOURCE + "/calendar_dates_v1.json",
        ),
        "configuration": {
            "fixture_scope": "existing_actual_HTTP_Saved_clock_scope_rejection",
            "transport": "real loopback HTTP and SQLite",
            "original_api_restart": "not_exercised",
            "retained_sqlite_counts": {"atp-bad.db": 1},
            "assertion_evidence": "executed pinned assertions; not captured HTTP transcripts",
            "earth": {"weeks_per_year": 52, "season_start_year_week": 1,
                      "start_year": 2025, "season_count": 2},
            "fax": {"weeks_per_year": 61, "season_start_year_week": 37,
                    "start_year": 2000, "season_count": 50},
            "scope": (
                "Reject wrong/duplicate years, foreign Branch and W61 source preview; "
                "read-only ATP projection, not generic incompatible import resolution."
            ),
        },
    },
})
