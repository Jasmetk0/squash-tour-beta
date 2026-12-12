"""Exact archive selections for the shared internal acceptance workflow."""
from __future__ import annotations

from hashlib import sha256
from pathlib import PurePath

FULL = "tests/api/test_full_run_archive_api.py"
CUSTOM = "tests/api/test_custom_run_archive_api.py"
COMPACT = "tests/api/test_compact_snapshot_api.py"
CHECKPOINT = "tests/tools/test_calendar_archive_checkpoint.py"
IMPORT_DRIVER = "web/acceptance/saved_branch_archive_import_browser.py"
COMPACT_DRIVER = "web/acceptance/compact_snapshot_export_browser.py"

SOURCES = (
    FULL, CUSTOM, COMPACT, "pyproject.toml", "tests/conftest.py",
    "tests/api/test_run_branch_archive_api.py",
    "tests/api/test_saved_revision_history_api.py",
    "tests/api/test_player_generation_calendar_gate.py",
    "tests/application/test_standalone_match_acceptance.py",
    "tests/support/run_branch_archive_http.py",
    "src/beta_engine/domain/run_branch_archive.py",
    "src/beta_engine/application/run_branch_archive_service.py",
    "src/beta_engine/api/routers/admin_run_archives.py",
    "src/beta_engine/infrastructure/db/run_branch_archive.py",
    "src/beta_engine/infrastructure/db/saved_v2_store.py",
)
BROWSER_SOURCES = (
    "scripts/native_tour_browser_acceptance.py", "web/package-lock.json",
    ".github/requirements/saved-branch-browser.lock.txt",
)
API_SPECS = {
    "full": (FULL, (
        "test_full_archive_cold_roundtrip_saved_v2_includes_every_branch",
        "test_full_export_rejects_new_branch_or_dirty_branch_without_affecting_branch_mode",
    ), ("target.db", "stale.db"),
        "Three Branches, Saved v2, deleted source, independent target process and restart, "
        "exact replay, stale selection and dirty Branch rejection"),
    "custom": (CUSTOM, (
        "test_custom_archive_deduplicates_shared_history_and_cold_restores",
        "test_custom_export_binds_other_selected_head_and_rejects_foreign_ids",
    ), ("custom-target.db", "custom-scope.db"),
        "Two selected forks, one shared owner dependency and one omitted fork. "
        "Cold restore, restart, exact replay, foreign ID and stale selection rejection"),
    "compact": (COMPACT, (
        "test_compact_snapshot_of_non_viewer_branch_exports_only_current_saved_state",
        "test_compact_snapshot_guards_and_corruption",
        "test_compact_snapshot_of_materialized_played_fork_is_self_contained",
    ), ("target.db", "compact-guards.db", "compact-fork.db"),
        "One current non-Viewer Saved head, standalone validation without SQLite, "
        "corruption and restore rejection, materialized played fork"),
}
# The recovery row consumes the full proofs without re-executing or counting them twice.
EXPORT_ROWS = {
    "export_full": ("export-full-api", "export-full-browser", "export-checkpoint-api"),
    "export_custom": ("export-custom-api", "export-custom-browser"),
    "export_compact": ("export-compact-api", "export-compact-browser"),
    "independent_recovery": ("export-full-api", "export-full-browser", "export-checkpoint-api"),
}

FULL_GAPS = ("archived_branches", "legacy_checkpoint_ownership",
             "all_required_package_and_competition_content")
EXPORT_GAPS = {
    "export_full": {
        "remaining_requirements": FULL_GAPS,
        "reason": "The played fixture covers active Branches. Archived Branches, legacy "
                  "checkpoint ownership and full Package and competition content remain unproved.",
    },
    "export_custom": {
        "remaining_requirements": ("checkpoint_selection", "history_depth_selection",
                                   "additional_data_selection"),
        "reason": "Selected Branches and dependencies do not exercise explicit checkpoint, "
                  "history depth or additional data selection.",
    },
    "independent_recovery": {
        "remaining_requirements": FULL_GAPS,
        "reason": "The independent restart covers the retained active graph. Recovery of "
                  "the outstanding full-archive content is still required.",
    },
}

BROWSERS = {
    "export-full-browser": (IMPORT_DRIVER, (), 10),
    "export-custom-browser": (IMPORT_DRIVER, ("--custom",), 5),
    "export-compact-browser": (COMPACT_DRIVER, (), 9),
}


def export_components() -> dict:
    components = {
        "export-checkpoint-api": {
            "row_id": "export_full", "restart_kind": None, "kind": "pytest",
            "collect_only": True, "timeout_seconds": 600,
            "source_paths": (*SOURCES, CHECKPOINT),
            "selectors": (CHECKPOINT + "::test_full_archive_restores_safety_checkpoint_and_audit",),
            "configuration": {
                "mode": "full", "data": "synthetic_viewer_change",
                "scope": "One pre-restore safety checkpoint, audit and two active Branches. "
                         "Deleted source, cold import, restart and exact retry.",
                "retained_sqlite_counts": {"checkpoint-target.db": 1},
            },
        },
    }
    for mode, (source, tests, databases, scope) in API_SPECS.items():
        row = "export_" + mode
        api, browser, *_ = EXPORT_ROWS[row]
        base = {"row_id": row, "restart_kind": None}
        fixture = {"mode": mode, "match_seed": 777, "data": "synthetic_manual_pair"}
        components[api] = {
            **base, "kind": "pytest", "collect_only": True, "timeout_seconds": 600,
            "source_paths": SOURCES,
            "selectors": tuple(source + "::" + name for name in tests),
            "configuration": {
                **fixture, "scope": scope, "retained_sqlite_counts": dict.fromkeys(databases, 1),
            },
        }
        driver, flags, minutes = BROWSERS[browser]
        components[browser] = {
            **base, "kind": "browser", "selectors": (),
            "source_paths": (*SOURCES, *BROWSER_SOURCES, driver),
            "timeout_seconds": minutes * 60 + 20,
            "configuration": {
                **fixture, "driver": driver, "flags": list(flags), "languages": ["en", "cs"],
                "scope": (
                    "Saved v2, compact downloads before and after explicit Save, same-state "
                    "archive comparisons, isolated reader, no playable restore"
                    if mode == "compact" else
                    "Source removed, independent target, two retained Branches, name collision, "
                    "lost response and exact retry, real backend restart, history and replay"
                ),
            },
        }
    return components


def browser_root(identity: str, output: PurePath) -> str:
    # Drivers require a fresh direct child of work/. No artifact controls a path on disk.
    token = sha256(output.as_posix().encode()).hexdigest()[:24]
    return f"work/release-{identity}-{token}"


def browser_argv(identity: str, python: str, output: PurePath) -> list[str]:
    driver, flags, minutes = BROWSERS[identity]
    return [
        "timeout", "--signal=TERM", "--kill-after=10s", f"{minutes}m",
        python, driver, *flags, "--root", browser_root(identity, output),
    ]
