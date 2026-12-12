"""History selection and tamper guards; synthetic bundles are not runtime evidence."""
from __future__ import annotations

from collections import Counter
import shutil

import pytest

from tests.tools.calendar_evidence_fixture import (
    SHA, component_fixture, emit, junit_bytes, save_report,
)
from tests.tools.test_calendar_acceptance import completed_components, make_composition
from tools.release_calendar_evidence import validate_component
from tools.release_calendar_plan import COMPONENTS, ROW_COMPONENTS

pytestmark = pytest.mark.pr_critical

# Independent required selections: deleting a negative from the plan cannot make
# these guards silently follow that deletion.
EXPECTED = {
    "history-api": ("tests/api/test_saved_revision_history_api.py", (
        "test_saved_revision_history_api_supports_historical_branching",
        "test_saved_revision_history_api_is_scoped_and_fail_closed",
        "test_saved_revision_restore_api_requires_confirmation_and_returns_checkpoint",
        "test_saved_revision_recovery_activity_api_is_scoped_and_fail_closed",
        "test_saved_revision_restore_api_rejects_uncaptured_ranking",
        "test_saved_revision_restore_api_restores_captured_ranking_to_empty",
        "test_independent_ranking_save_api",
    )),
    "history-service": ("tests/application/test_saved_revision_history.py", (
        "test_history_reads_shared_lineage_oldest_first_without_mutation",
        "test_history_hides_revisions_outside_selected_branch_lineage",
        "test_history_rejects_tampered_shared_ancestor_fail_closed",
        "test_history_validates_shared_fork_origin_after_branch_has_own_revisions",
        "test_cached_revision_validation_still_rejects_ancestor_corruption[payload]",
        "test_cached_revision_validation_still_rejects_ancestor_corruption[summary]",
        "test_cached_revision_validation_still_rejects_ancestor_corruption[sequence]",
        "test_cached_revision_validation_still_rejects_ancestor_corruption[owner]",
        "test_cached_revision_validation_still_rejects_ancestor_corruption[rehashed_component]",
        "test_revision_validation_cache_keeps_no_payloads_and_returns_independent_reads",
        "test_history_page_reuses_verified_rows_and_keeps_exact_summaries",
        "test_long_lineage_keeps_proofs_yet_rejects_changed_ancestor_after_success[payload]",
        "test_long_lineage_keeps_proofs_yet_rejects_changed_ancestor_after_success[summary]",
        "test_long_lineage_keeps_proofs_yet_rejects_changed_ancestor_after_success[content_hash]",
        "test_long_lineage_keeps_proofs_yet_rejects_changed_ancestor_after_success[parent]",
    )),
    "history-source-guards": ("tests/api/test_run_branch_archive_boundaries.py", (
        "test_corrupt_actual_source_lineage_cannot_be_exported[foreign_head]",
        "test_corrupt_actual_source_lineage_cannot_be_exported[bad_hash]",
        "test_corrupt_actual_source_lineage_cannot_be_exported[cycle]",
    )),
}
NEGATIVE_CASES = (
    ("history-api", "test_saved_revision_history_api_is_scoped_and_fail_closed"),
    ("history-service", "test_cached_revision_validation_still_rejects_ancestor_corruption[owner]"),
    ("history-source-guards", "test_corrupt_actual_source_lineage_cannot_be_exported[cycle]"),
)


@pytest.mark.parametrize("identity", EXPECTED)
def test_history_plan_preserves_exact_negatives_and_does_not_invent_restart(identity):
    source, names = EXPECTED[identity]
    plan = COMPONENTS[identity]
    assert set(plan["selectors"]) == {source + "::" + name for name in names}
    assert len(plan["selectors"]) == len(names)
    assert plan["row_id"] == "history_scope_corruption"
    assert plan["kind"] == "pytest"
    assert plan["restart_kind"] is None
    assert plan["configuration"]["original_api_restart"] == "not_exercised_by_history_suite"
    assert set(ROW_COMPONENTS["history_scope_corruption"]) == set(EXPECTED)
    assert source in plan["source_paths"]
    assert plan["timeout_seconds"] == 600


@pytest.mark.parametrize("identity", EXPECTED)
def test_history_synthetic_bundle_validates_without_becoming_runtime_proof(tmp_path, identity):
    root, _ = component_fixture(tmp_path, identity)
    report = validate_component(root / "result.json", SHA)
    observed = report["verified_observations"]
    assert observed["junit"]["executed_nodes"] == list(COMPONENTS[identity]["selectors"])
    assert observed["retained_sqlite_counts"] == COMPONENTS[identity]["configuration"]["retained_sqlite_counts"]
    assert report["release_approved"] is False
    assert "restart" not in observed


@pytest.mark.parametrize("identity,name", NEGATIVE_CASES)
@pytest.mark.parametrize("mutation", ["omit", "replace"])
def test_rehashed_green_junit_cannot_omit_or_substitute_negative(tmp_path, identity, name, mutation):
    root, report = component_fixture(tmp_path, identity)
    nodes = list(COMPONENTS[identity]["selectors"])
    target = EXPECTED[identity][0] + "::" + name
    index = nodes.index(target)
    if mutation == "omit":
        nodes.pop(index)
    else:
        nodes[index] = EXPECTED[identity][0] + "::test_unrequested_positive"
    emit(root / "junit.xml", junit_bytes(nodes))
    save_report(root, report)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("identity", EXPECTED)
@pytest.mark.parametrize("mutation", ["omit", "duplicate", "rename"])
def test_rehashed_sqlite_inventory_must_retain_each_negative_fixture(tmp_path, identity, mutation):
    root, report = component_fixture(tmp_path, identity)
    database = next((root / "pytest").rglob("*.db"))
    if mutation == "omit":
        database.unlink()
    elif mutation == "duplicate":
        target = root / "pytest/duplicate" / database.name
        target.parent.mkdir()
        shutil.copyfile(database, target)
    else:
        database.rename(database.with_name("unrequested.db"))
    save_report(root, report)
    with pytest.raises(ValueError, match="SQLite fixture inventory"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("identity", EXPECTED)
@pytest.mark.parametrize("status,expected", [("missing", "pending"), ("failed", "failed")])
def test_history_failure_or_missing_proof_preserves_independent_rows(
        tmp_path, monkeypatch, identity, status, expected):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.report["component_results"][identity] = {"status": status}
    run.calendar_rows()
    assert run.rows["history_scope_corruption"]["status"] == expected
    assert run.rows["w80"]["status"] == "passed"
    assert run.rows["calendar_extension"]["status"] == "passed"
    assert run.rows["export_compact"]["status"] == "passed"
    assert all(run.rows[key]["status"] == "blocked" for key in (
        "export_full", "export_custom", "independent_recovery"))
    assert run.finish() == 1
    assert run.report["gate"]["evidence_status"] == "incomplete"
    assert run.report["gate"]["release_approved"] is False


def test_history_inventory_includes_all_cases_and_immutable_long_lineage_source():
    counts = Counter()
    for identity in EXPECTED:
        counts.update(COMPONENTS[identity]["configuration"]["retained_sqlite_counts"])
    assert sum(counts.values()) == 26
    assert counts["cached-history.db"] == 5
    assert counts["long-history.db"] == 4
    assert counts["source.db"] == 1
    assert sum(len(COMPONENTS[key]["selectors"]) for key in EXPECTED) == 25
