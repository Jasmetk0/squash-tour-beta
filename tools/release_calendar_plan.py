"""Pinned execution contracts for calendar and Saved-history acceptance."""
from __future__ import annotations

from pathlib import Path

from tools.release_calendar_exports import (
    BROWSERS, EXPORT_GAPS, EXPORT_ROWS, browser_argv, export_components,
)
from tools.release_calendar_history import HISTORY_CONTRACTS
from tools.release_calendar_semantics import SEMANTIC_CONTRACTS
from tools.release_calendar_shell import SHELL_ID, SHELL_PLAN, shell_argv

WORKER = "tests/api/test_native_full_simulation_tasks.py"
FINAL = "tests/api/test_native_final_week_closing.py"
EXTENSION = "tests/api/test_run_calendar_extension_commit_api.py"
SPORTING = "tests/api/test_calendar_sporting_horizon_extension.py"
BROWSER = "scripts/native_tour_browser_acceptance.py"
RESTART_SECONDS = 600
COLLECT_SECONDS = 120
ACCEPTANCE_EVENT = "internal_calendar_acceptance"

COMMON_SOURCES = (
    "pyproject.toml", "tests/conftest.py",
    "tests/api/test_calendar_tour_flow.py",
    "tests/api/test_saved_revision_history_api.py",
    "tests/api/test_run_working_draft_api.py",
    "tests/api/test_calendar_standalone_match_flow.py",
    "tests/api/test_calendar_opening_knockout_flow.py",
    "tests/api/test_calendar_sporting_week_flow.py",
    "tests/api/test_calendar_population_sporting_checkpoint.py",
    "tests/api/test_calendar_initial_health.py",
    "tests/api/test_calendar_health_edit.py",
    "tests/api/test_calendar_continuation_flow.py",
    "tests/api/test_native_fork_public_continuation.py",
)
SAVED_SOURCES = (
    EXTENSION, SPORTING,
    "tests/api/test_calendar_knockout_awards_flow.py",
    "tests/api/test_calendar_signed_knockout_standings_flow.py",
)
SAVED_NODES = (
    EXTENSION + "::test_http_two_branches_review_save_history_retry_and_cold_restart",
    EXTENSION + "::test_http_late_branch_invalidates_old_review_and_is_not_dropped",
    SPORTING + "::test_saved_scored_knockout_extension_restart_and_historical_restore[clock0]",
    SPORTING + "::test_saved_scored_knockout_extension_restart_and_historical_restore[clock1]",
    SPORTING + "::test_unsaved_awards_and_deleted_live_match_block_extension_without_writes",
    SPORTING + "::test_saved_exhibition_can_extend_without_replaying_or_resigning",
)


def _sources(*paths: str) -> tuple[str, ...]:
    return tuple(sorted(set((*COMMON_SOURCES, *paths))))


def _calendar(width: int, offset: int, year: int, seasons: int) -> dict:
    return {"weeks_per_year": width, "season_start_year_week": offset,
            "start_year": year, "season_count": seasons}


def _pytest(row: str, selectors: tuple[str, ...], configuration: dict,
            paths: tuple[str, ...], restart: str | None = None) -> dict:
    return {
        "row_id": row, "kind": "pytest", "selectors": selectors,
        "configuration": {
            "fixture_scope": "existing_synthetic_production_http_sqlite_contracts",
            "source_of_fixture_policy": "exact pinned test and helper files",
            "original_api_restart": "new_application_repository_thread_and_sqlite_reopen",
            "negative_tests": "existing intentional fault injection/corruption retained",
            **configuration,
        },
        "source_paths": _sources(*paths),
        # Leave time within the existing 90-minute job for cold probes and upload.
        "timeout_seconds": 4500, "restart_kind": restart,
    }


COMPONENTS = {
    "w80-worker": _pytest(
        "w80",
        (WORKER + "::test_native_task_actual_match_points_all_weeks_and_real_season_rollover[w80]",),
        {"calendar": _calendar(80, 80, 2100, 2), "players": 4,
         "full_simulation_seed": 231, "forked": True,
         "target": {"season_index": 1, "week": 1},
         "late_edition": {"edition_id": "worker-cup", "matches": 3, "points": 220},
         "scope": "all actual native-worker week boundaries and real season rollover"},
        (WORKER,), "worker",
    ),
    "extension-saved": _pytest(
        "calendar_extension", SAVED_NODES,
        {"cases": [
            {"scope": "two Branches and exact extension retry",
             "calendar": _calendar(52, 35, 2030, 3), "new_season_count": 6},
            {"scope": "late Branch invalidates reviewed Branch set"},
            {"scope": "scored knockout, replay and historical restore",
             "calendar": _calendar(52, 1, 2030, 1), "new_season_count": 3},
            {"scope": "scored knockout, replay and historical restore",
             "calendar": _calendar(80, 37, 2100, 1), "new_season_count": 3},
            {"scope": "dirty/corrupt sport blocks extension without writes"},
            {"scope": "Saved exhibition extends without replay or resigning"},
        ]}, SAVED_SOURCES,
    ),
    "extension-final-best-one": _pytest(
        "calendar_extension",
        (FINAL + "::test_real_two_editions_outgoing_best_one_counts_one_result_per_player",),
        {"calendar": _calendar(5, 3, 2040, 1), "players": 4,
         "scope": "two real Editions; outgoing Best One counts exactly one result per player"},
        (FINAL, WORKER, "tests/api/native_final_week_tamper.py", *SAVED_SOURCES),
    ),
}

for _label, _width, _offset, _year, _forked in (
    ("short-original", 4, 2, 2040, False),
    ("short-fork", 4, 4, 2040, True),
    ("w52", 52, 1, 2030, False),
    ("w61", 61, 37, 2000, True),
    ("w80", 80, 79, 2100, True),
):
    COMPONENTS["extension-final-" + _label] = _pytest(
        "calendar_extension",
        (FINAL + "::test_real_final_week_edition_closing_save_restart_and_extension["
         + _label + "]",),
        {"calendar": _calendar(_width, _offset, _year, 1), "players": 4,
         "forked": _forked, "new_season_count": 2,
         "scope": "real final-week sport, explicit closure, extension and new S2W1 command",
         "late_edition": {"edition_id": "terminal-cup", "matches": 3, "points": 220}},
        (FINAL, WORKER, "tests/api/native_final_week_tamper.py", *SAVED_SOURCES),
        "extension" if _label == "w80" else None,
    )

COMPONENTS["w80-browser"] = {
    "row_id": "w80", "kind": "browser", "selectors": (),
    "configuration": {
        "fixture_scope": "existing_synthetic_native_tour_browser",
        "calendar": _calendar(80, 80, 2030, 3), "players": 1000,
        "played_editions": 2, "matches_per_edition": 7,
        "final_week": {"season_index": 0, "week": 6},
        "process_restart": "actual_backend_OS_process_between_Editions",
        "inner_timeout_seconds": 1080, "termination_grace_seconds": 10,
        "scope": "separate W80-calendar browser through W6, not all80 browser weeks",
    },
    "source_paths": _sources(BROWSER, "tests/api/test_calendar_knockout_health_flow.py"),
    # GNU timeout preserves the existing 18m TERM + 10s KILL contract.
    "timeout_seconds": 1100, "restart_kind": None,
}
for _identity, _contract in HISTORY_CONTRACTS.items():
    COMPONENTS[_identity] = _pytest(
        "history_scope_corruption",
        tuple(_contract["source"] + "::" + node for node in _contract["tests"]),
        _contract["configuration"], (_contract["source"], *_contract.get("helpers", ())),
    )
    COMPONENTS[_identity]["timeout_seconds"] = 600

for _identity, _contract in SEMANTIC_CONTRACTS.items():
    COMPONENTS[_identity] = _pytest(
        "calendar_semantics",
        tuple(_contract["source"] + "::" + node for node in _contract["tests"]),
        _contract["configuration"], (_contract["source"], *_contract.get("helpers", ())),
    )
    COMPONENTS[_identity]["collect_only"] = True

COMPONENTS.update(export_components())
COMPONENTS[SHELL_ID] = SHELL_PLAN

# This is a versioned acceptance boundary, never supplied by a result artifact.
ROW_INCOMPLETE_SCOPE = {
    **EXPORT_GAPS,
    "calendar_semantics": {
        "remaining_requirements": (
            "pre_start_calendar_edit_and_post_start_basis_lock",
            "fixed_application_deadlines_across_calendars",
            "annual_world_inputs_use_mapped_calendar_year",
            "reviewed_incompatible_calendar_import",
            "dependent_entry_qualification_revalidation",
            "compatible_partial_import_after_conflict_resolution",
        ),
        "reason": (
            "Calendar conversions, age, expiry and Saved contracts are selected; "
            "pre-start calendar edits/post-start basis lock, fixed application deadlines, "
            "mapped-year world inputs and the general reviewed incompatible-import "
            "flow remain unproved."
        ),
    },
}

API_COMPONENTS = tuple(k for k, v in COMPONENTS.items() if v["kind"] == "pytest")
ROW_COMPONENTS = {
    row: tuple(k for k, v in COMPONENTS.items() if v["row_id"] == row)
    for row in ("w80", "calendar_extension", "history_scope_corruption", "calendar_semantics")
}
ROW_COMPONENTS.update(EXPORT_ROWS)
ROW_COMPONENTS["shell_1000"] = (SHELL_ID,)


def build_collect_argv(component_id: str, python_executable: str,
                       output: Path) -> list[str]:
    component = COMPONENTS[component_id]
    if not component.get("collect_only"):
        raise ValueError("This component has no independent collection contract")
    return [python_executable, "-m", "pytest", "-o", "addopts=", "-q", "--collect-only",
            *component["selectors"]]


def build_argv(component_id: str, python_executable: str, output: Path) -> list[str]:
    component = COMPONENTS[component_id]
    if component_id == SHELL_ID:
        return shell_argv(python_executable, output)
    if component_id in BROWSERS:
        return browser_argv(component_id, python_executable, output)
    if component["kind"] == "pytest":
        return [
            python_executable, "-m", "pytest", "-vv", "-s", "--maxfail=1",
            "--durations=10", *component["selectors"],
            "--junitxml", str(output / "junit.xml"), "--basetemp", str(output / "pytest"),
        ]
    return [
        "timeout", "--signal=TERM", "--kill-after=10s", "18m", python_executable,
        BROWSER, "--root", str(output / "browser"),
        "--width", "80", "--offset", "80", "--players", "1000",
    ]


def build_restart_argv(component_id: str, python_executable: str,
                       output: Path, sha: str) -> list[str]:
    kind = COMPONENTS[component_id]["restart_kind"]
    if kind is None:
        raise ValueError("This component has no independent process-reopen probe")
    return [
        python_executable, "-m", "tools.release_calendar_restart",
        "--expected-sha", sha, "--pytest-root", str(output / "pytest"),
        "--kind", kind, "--output", str(output / "restart"),
    ]
