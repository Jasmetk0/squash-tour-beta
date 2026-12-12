"""Existing Saved-history contracts; expected assertions are not observed responses."""
from __future__ import annotations

API_SOURCE = "tests/api/test_saved_revision_history_api.py"
SERVICE_SOURCE = "tests/application/test_saved_revision_history.py"

API_TESTS = (
    "test_saved_revision_history_api_supports_historical_branching",
    "test_saved_revision_history_api_is_scoped_and_fail_closed",
    "test_saved_revision_restore_api_requires_confirmation_and_returns_checkpoint",
    "test_saved_revision_recovery_activity_api_is_scoped_and_fail_closed",
    "test_saved_revision_restore_api_rejects_uncaptured_ranking",
    "test_saved_revision_restore_api_restores_captured_ranking_to_empty",
    "test_independent_ranking_save_api",
)
SERVICE_TESTS = (
    "test_history_reads_shared_lineage_oldest_first_without_mutation",
    "test_history_hides_revisions_outside_selected_branch_lineage",
    "test_history_rejects_tampered_shared_ancestor_fail_closed",
    "test_history_validates_shared_fork_origin_after_branch_has_own_revisions",
    *(
        "test_cached_revision_validation_still_rejects_ancestor_corruption[" + label + "]"
        for label in ("payload", "summary", "sequence", "owner", "rehashed_component")
    ),
    "test_revision_validation_cache_keeps_no_payloads_and_returns_independent_reads",
    "test_history_page_reuses_verified_rows_and_keeps_exact_summaries",
    *(
        "test_long_lineage_keeps_proofs_yet_rejects_changed_ancestor_after_success["
        + label + "]"
        for label in ("payload", "summary", "content_hash", "parent")
    ),
)

COMMON_CONFIGURATION = {
    "source_of_fixture_policy": "exact pinned test and helper files",
    "original_api_restart": "not_exercised_by_history_suite",
    "assertion_evidence": "executed pinned pytest assertions; not captured HTTP transcripts",
    "negative_tests": "intentional disposable SQLite corruption retained without repair",
    "scope": "Saved history reachability, fail-closed lineage/hash/scope checks and restore",
}
HISTORY_CONTRACTS = {
    "history-api": {
        "source": API_SOURCE,
        "tests": API_TESTS,
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_http_sqlite_history_contracts",
            "transport": "real loopback HTTP; one application/thread context per database",
            "assertion_scope": [
                "shared ancestry, chronological history, pagination and historical fork",
                "cross-Run revision and missing Branch rejected with HTTP 404",
                "tampered Saved summary rejected by history and recovery with HTTP 409",
                "explicit restore confirmation, checkpoint, audit and stale-retry rejection",
                "uncaptured ranking rejects restore without changing history or draft",
                "captured ranking restore and independent ranking Save",
            ],
            "retained_sqlite_counts": {
                "revision-history-api.db": 1,
                "revision-history-api-errors.db": 1,
                "revision-restore-api.db": 1,
                "recovery-activity-api-errors.db": 1,
                "restore-ranking-api.db": 1,
                "restore-captured-ranking-api.db": 1,
                "independent-ranking-api.db": 1,
            },
        },
    },
    "history-source-guards": {
        "source": "tests/api/test_run_branch_archive_boundaries.py",
        "helpers": (
            "tests/api/test_run_branch_archive_api.py",
            "tests/api/test_player_generation_calendar_gate.py",
            "tests/application/test_run_package_review_acceptance.py",
            "tests/application/test_standalone_match_acceptance.py",
            "tests/support/run_branch_archive_http.py",
        ),
        "tests": tuple(
            "test_corrupt_actual_source_lineage_cannot_be_exported[" + label + "]"
            for label in ("foreign_head", "bad_hash", "cycle")
        ),
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_http_sqlite_source_lineage_rejection",
            "transport": "real loopback HTTP; one application/thread context per database",
            "assertion_scope": [
                "foreign Run HEAD, bad content hash and correctly rehashed self-cycle",
                "export preview rejects invalid source with HTTP 409 and unchanged SQL dump",
            ],
            "export_scope": "source rejection only; no successful export or recovery proof",
            "retained_sqlite_counts": {
                "source-foreign_head.db": 1, "source-bad_hash.db": 1, "source-cycle.db": 1,
            },
        },
    },
    "history-service": {
        "source": SERVICE_SOURCE,
        "tests": SERVICE_TESTS,
        "configuration": {
            **COMMON_CONFIGURATION,
            "fixture_scope": "existing_production_application_repository_file_sqlite_contracts",
            "transport": "direct production services/repository; no HTTP or Chromium",
            "assertion_scope": [
                "shared ancestry oldest-first and unchanged authoritative state after reads",
                "Run/Branch scope and invalid fork-origin rejection",
                "ancestor payload, summary, sequence, owner and rehashed component corruption",
                "cache returns independent values; paging validates hidden ancestors",
                "151 real Saved revisions reject changed old payload, summary, hash or parent",
            ],
            "cache_instrumentation": "existing decoder counting/fail-on-unneeded-decode only",
            "long_lineage": {
                "explicit_saves": 150, "saved_revisions": 151,
                "isolated_sqlite_backups": 4,
            },
            "retained_sqlite_counts": {
                "revision-history.db": 1,
                "revision-history-scope.db": 1,
                "revision-history-hash.db": 1,
                "revision-history-fork.db": 1,
                "cached-history.db": 5,
                "cached-independent.db": 1,
                "paged-history.db": 1,
                "long-history.db": 4,
                "source.db": 1,
            },
        },
    },
}
