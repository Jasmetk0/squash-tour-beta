"""Verify the original Shell driver, browser outputs and the corresponding Saved Run."""
from __future__ import annotations

from contextlib import closing
import json
from pathlib import Path, PurePosixPath
import sqlite3

from tools.release_calendar_checks import (
    PNG_SIGNATURE, SQLITE_SIGNATURE, check_fields, check_signature, mapping, read_json,
    require, sqlite_evidence_copy,
)
from tools.release_calendar_shell import API, CLOCK, service_argv
from tools.release_calendar_shell_state import validate_shell_state

IMAGES = (
    "01-global-home.png",
    "02-created-run.png",
    "02b-history-lineage.png",
    "02c-saved-compare-ab.png",
    "03-run-management.png",
    "04-selective-world-saved.png",
    "08-custom-calendar-review.png",
    "09-custom-calendar-reopened.png",
    "10-custom-calendar-player-preview.png",
    "11-custom-calendar-population-saved.png",
    "12-custom-calendar-saved-players.png",
    "13-custom-calendar-initial-health-saved.png",
    "14-custom-calendar-health-edit-saved.png",
    "15-custom-calendar-horizon-extended.png",
    "16-calendar-native-real-match-saved.png",
    "17-calendar-real-knockout-saved.png",
    "18-scored-knockout-horizon-extended.png",
    "19-stateful-continuation-saved-replayed.png",
    "20-native-sporting-week-two-saved-replayed.png",
)
NAVIGATION = (
    "neutral_start",
    "empty_branch_ranking_not_fabricated",
    "history_lineage_browser_read_only",
    "viewer_branch_preserved",
    "sidebar_hover_without_shift",
    "sidebar_preferences_persisted",
    "missing_saved_player_identity_no_fallback",
    "run_management",
    "canonical_saved_players_empty_and_shared_fork_fail_closed",
    "clean_run_exit_no_unsaved_warning",
    "real_unsaved_run_form_warning",
    "run_history_cancel_accept",
    "world_empty_run_no_fake_countries",
    "global_apply_guard_and_draft_recovery",
    "compare_saved_calendar_ab_exact_owner_and_empty_season",
    "history_saved_compare_ab_read_only",
    "world_partial_saved_copy_fails_closed",
    "returned_global_and_explicit_recent_run",
    "explicit_reopen",
)
KNOCKOUT = (
    "sporting_week_preparation_saved_reloaded",
    "week_two_actual_match_consumes_developed_recovered_checkpoint",
    "week_two_actual_match_saved_reloaded_exact_replay",
    "official_transition_and_health_healing_not_claimed",
    "continued_match_consumes_prior_fatigue_and_57_attributes",
    "continued_manual_save_reload_exact_replay",
    "continued_original_knockout_unchanged",
    "nonparticipant_57_record_saved_reloaded_unchanged",
    "population_checkpoint_preserved_after_extension",
    "same_pre_slot_semifinals",
    "winner_fed_final",
    "canonical_57_preview_read_only",
    "preview_source_exactly_played_and_saved",
    "all_matches_consume_57_attribute_projections",
    "health_input_bound_to_played_logs",
    "health_limitations_visible_without_numeric_effect",
    "post_semifinal_state_consumed_by_final",
    "six_evidenced_player_effects",
    "saved_player_checkpoints_cs_en",
    "cold_browser_reload",
    "exact_three_match_replay",
    "cs_en_browser",
    "source_branch_unchanged_before_extension",
    "reviewed_prepared_points",
    "points_unpublished",
    "signed_as_of_scoreboard",
    "exact_calendar_expiry",
    "all_branch_extension_after_saved_sport",
    "scored_history_byte_identical_after_extension",
    "extended_replay_and_browser_reload",
)


def check_inventory(root: Path, files: dict) -> None:
    required = {*IMAGES, "evidence.json", "api.log", "web.log", "services.json", "browser.sqlite"}
    allowed = required | {"browser.sqlite-wal", "browser.sqlite-shm"}
    directory = root / "browser"
    actual = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()}
    recorded = {p.removeprefix("browser/") for p in files if p.startswith("browser/")}
    require(required <= actual <= allowed and recorded == actual, "Shell browser inventory differs")
    for image in IMAGES:
        check_signature(directory / image, PNG_SIGNATURE, "Missing Shell screenshot")
    check_signature(directory / "browser.sqlite", SQLITE_SIGNATURE, "Missing Shell SQLite")


def check_services(data: dict, report: dict) -> None:
    directory = PurePosixPath(data["directory"])
    require(str(directory.parent) == report["execution_root"] and directory.name.startswith("shell-"),
            "Disposable Shell service root differs")
    check_fields(data, {"argv": service_argv(report["python_executable"], str(directory)),
                        "VITE_API_BASE_URL": API})
    pids = data["pids"]
    require(set(pids) == {"api", "web"} and len(set(pids.values())) == 2, "Shell process IDs differ")
    require(all(type(pid) is int and pid > 0 for pid in pids.values()), "Invalid Shell service PID")


def check_population(data: dict) -> None:
    check_fields(data["custom_calendar_creation"], {
        "saved_calendar": CLOCK, "preview_did_not_create_run": True,
        "edits_require_new_preview": True, "saved_revision_verified": True, "sporting_execution_claimed": False,
    })
    check_fields(data["custom_calendar_player_preview"], {
        "player_count": 1000, "weeks_per_year": 52, "preview_only": True,
        "saved_revision_unchanged": True, "paging_and_stale_reset": True,
    })
    check_fields(data["custom_calendar_population_adopt_save_reload"], {
        "player_count": 1000, "saved_inventory_total": 1000, "weeks_per_year": 52,
        "manual_save_verified": True, "reload_exact": True,
        "population_only": True, "adoption_did_not_save": True,
    })
    check_fields(data["custom_calendar_initial_health"], {
        "players": 1000, "manual_save": True, "reload_exact": True, "injury_history_created": False,
    })
    check_fields(data["custom_calendar_health_edit"], {
        "manual_save": True, "reload_exact": True, "preview_did_not_write": True,
        "confirmation_did_not_save": True,
    })
    check_fields(data["custom_calendar_horizon_extension"], {
        "reviewed_all_branches": True, "explicit_confirm_and_save": True, "added_weeks": 104,
        "preserved_initial_population": 1000, "old_saved_revision_byte_identical": True,
        "old_health_records_preserved": True, "original_calendar_provenance": CLOCK,
        "reload_run_seasons": 5, "cs_en_admin_flow": True, "simulation_started": False,
    })


def check_sport(data: dict) -> None:
    match = data["calendar_native_match_save_replay"]
    check_fields(match, {
        "run_id": data["custom_calendar_creation"]["run_id"],
        "forked_from_population_revision":
            data["custom_calendar_population_adopt_save_reload"]["saved_revision_id"],
        "actual_match_engine": True, "manual_save": True, "cold_browser_reload": True,
        "cs_en_browser": True, "original_branch_head_intact": True,
        "weeks_per_year": 52, "season_count": 5, "deterministic_replay": True,
    })
    require(type(match["rally_count"]) is int and match["rally_count"] > 20,
            "Missing actual match rally log")
    check_fields(data["calendar_native_four_player_knockout"], {
        **dict.fromkeys(KNOCKOUT, True), "actual_match_engine_matches": 3,
        "population_sporting_checkpoint_count": 1000, "continued_actual_match_count": 2,
        "forked_from_saved_health_revision": data["custom_calendar_horizon_extension"]["new_saved_head"],
    })


def check_completion(data: dict, log: str) -> None:
    marker = "PREALPHA_SHELL_BROWSER_PASSED "
    lines = [line[len(marker):] for line in log.splitlines() if line.startswith(marker)]
    require(len(lines) == 1, "Missing or duplicate Shell completion")
    check_fields({"stdout": json.loads(lines[0])}, {"stdout": data})
    check_fields(data, {
        **dict.fromkeys(NAVIGATION, True), "browser_errors": [], "labs_without_run": 3,
        "language_persisted": "en", "run_home_canonical_segments": [50, 61],
    })
    check_population(data)
    check_sport(data)


def validate_shell(root: Path, files: dict, report: dict) -> dict:
    check_inventory(root, files)
    services = read_json(root, files["browser/services.json"])
    check_services(services, report)
    result = read_json(root, files["browser/evidence.json"])
    check_fields(result, {"errors": []})
    data = mapping(result.get("evidence"), "Missing Shell report")
    check_completion(data, (root / "main.log").read_text(encoding="utf-8"))
    database = files["browser/browser.sqlite"]
    with sqlite_evidence_copy(root, database, files) as copy:
        with closing(sqlite3.connect(copy.as_uri() + "?mode=ro", uri=True)) as db:
            require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)], "Invalid Shell database")
            observed = validate_shell_state(db, data)
    return {**observed, "screenshot_count": len(IMAGES), "database_sha256": database["sha256"],
            "sports_week": 2, "rallies": data["calendar_native_match_save_replay"]["rally_count"],
            "official_season_transition_claimed": False, "manual_pair_claimed": False}
