"""Guard calendar-semantic evidence; synthetic bundles are never runtime proof."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from pathlib import PurePosixPath
import shutil
from xml.etree import ElementTree

import pytest

from tests.tools.calendar_evidence_fixture import (
    SHA, component_fixture, emit, junit_bytes, save_report, sqlite_fixture,
)
from tests.tools.test_calendar_acceptance import completed_components, make_composition
from tools import run_calendar_acceptance as runner
from tools.release_calendar_evidence import validate_component
from tools.release_calendar_plan import (
    COLLECT_SECONDS, COMPONENTS, ROW_COMPONENTS, ROW_INCOMPLETE_SCOPE,
    build_collect_argv,
)

# Keep these evidence contracts in the existing focused PR-critical selection.
pytestmark = pytest.mark.pr_critical


# Independent required counts and inventories: a plan omission cannot make these
# expectations silently follow it. Pure contracts explicitly retain no database.
EXPECTED = {
    "semantic-math": (33, {}),
    "semantic-age": (18, {}),
    "semantic-development": (3, {}),
    "semantic-ranking": (5, {}),
    "semantic-creation": (5, {
        "custom-clock.db": 2, "preview.db": 1, "invalid.db": 1, "default.db": 1,
    }),
    "semantic-target-preview": (5, {
        "fax-targets.db": 1, "w52-targets.db": 3, "legacy-targets.db": 1,
    }),
    "semantic-authority": (8, {"calendar-authority.db": 8}),
    "semantic-weekly": (2, {"weekly.db": 2}),
    "semantic-expiry": (2, {"signed-standings.sqlite": 2}),
    "semantic-birth": (4, {"native-week.db": 4}),
    "semantic-projection": (8, {}),
    "semantic-import-preview": (1, {"atp-bad.db": 1}),
}
REQUIRED_BOUNDARIES = {
    "semantic-math": (
        "test_invalid_positions_rejected_instead_of_wrap_or_clamp",
        "test_run_scoped_ordinal_horizon_is_strict_not_modulo",
    ),
    "semantic-age": (
        "test_explicit_earth_clock_rejects_old_out_of_range_birthday_without_conversion",
        "test_missing_scale_retains_legacy_fax_age_and_week_meaning",
    ),
    "semantic-development": (
        "test_annual_exposure_is_inverse_W_and_weekly_recovery_is_not_rescaled",
        "test_development_reads_terminal_form_before_regression_and_is_seed_reproducible",
    ),
    "semantic-ranking": (
        "test_W_expiry_across_season_and_exact_boundary[52]",
        "test_W_expiry_across_season_and_exact_boundary[61]",
        "test_W_expiry_across_season_and_exact_boundary[80]",
        "test_disciplinary_zero_reduces_bestN_and_expires_in_real_weeks",
    ),
    "semantic-creation": (
        "test_invalid_calendar_requests_never_silently_fall_back_or_create_a_run",
    ),
    "semantic-target-preview": (
        "test_legacy_absent_calendar_and_tampered_current_metadata_fail_closed",
    ),
    "semantic-authority": (
        "test_verified_calendar_projection_still_binds_all_actual_saved_bytes[rehash-clock]",
        "test_verified_calendar_projection_still_binds_all_actual_saved_bytes[rehash-identity]",
        "test_history_absence_and_broken_explicit_metadata_are_distinct",
    ),
    "semantic-weekly": (
        "test_real_sporting_weeks_consume_terminal_state_then_drive_new_matches_and_restore[clock0]",
        "test_real_sporting_weeks_consume_terminal_state_then_drive_new_matches_and_restore[clock1]",
    ),
    "semantic-expiry": (
        "test_w52_w80_signed_as_of_standings_replay_expiry_restart_restore[clock0]",
        "test_w52_w80_signed_as_of_standings_replay_expiry_restart_restore[clock1]",
    ),
    "semantic-birth": (
        "test_native_birth_week_is_atomic_signed_and_recoverable[earth]",
        "test_native_birth_week_is_atomic_signed_and_recoverable[fax]",
        "test_native_birth_week_is_atomic_signed_and_recoverable[extended]",
        "test_native_birth_week_is_atomic_signed_and_recoverable[short_year]",
    ),
    "semantic-projection": (
        "test_no_proportional_calendar_conversion[61]",
        "test_no_proportional_calendar_conversion[80]",
        "test_outside_horizon_never_becomes_a_clipped_phase",
        "test_partial_window_and_iso_week_53_remain_explicit_conflicts",
    ),
    "semantic-import-preview": (
        "test_previewer_rejects_wrong_saved_clock_scope_and_invalid_selected_year",
    ),
}


def collection_bytes(nodes: list[str] | tuple[str, ...], *, claimed_count=None) -> bytes:
    count = len(nodes) if claimed_count is None else claimed_count
    text = "Synthetic validator fixture; no pytest execution occurred.\n"
    text += "\n".join(nodes) + "\n\n"
    text += f"{count} tests collected in 0.01s\n"
    return text.encode("utf-8")


def semantic_fixture(tmp_path, identity="semantic-math"):
    """Extend the existing synthetic fixture without changing old contracts."""
    root, report = component_fixture(tmp_path, identity)
    nodes = COMPONENTS[identity]["selectors"]
    emit(root / "collect.log", collection_bytes(nodes))
    collect = deepcopy(report["commands"][0])
    collect.update(
        id="collect",
        argv=build_collect_argv(
            identity, report["python_executable"], PurePosixPath(report["execution_root"]),
        ),
        timeout_seconds=COLLECT_SECONDS,
        started_at_utc="2026-12-12T10:00:00+00:00",
        finished_at_utc="2026-12-12T10:00:01+00:00",
        elapsed_seconds=1.0,
    )
    report["commands"].insert(0, collect)
    report["evidence"]["collection"] = {"path": "collect.log"}
    save_report(root, report)
    return root, report


def test_semantic_plan_keeps_94_cases_and_honest_database_boundaries():
    assert set(ROW_COMPONENTS["calendar_semantics"]) == set(EXPECTED)
    assert {
        key for key, plan in COMPONENTS.items() if plan["row_id"] == "calendar_semantics"
    } == set(EXPECTED)
    nodes, databases = [], Counter()
    for identity, (count, expected_databases) in EXPECTED.items():
        plan = COMPONENTS[identity]
        assert len(plan["selectors"]) == count
        assert plan["kind"] == "pytest"
        assert plan["collect_only"] is True
        assert plan["restart_kind"] is None
        assert plan["configuration"]["retained_sqlite_counts"] == expected_databases
        assert "tests/support/fax_reference.py" in plan["source_paths"]
        names = {node.split("::", 1)[1] for node in plan["selectors"]}
        assert set(REQUIRED_BOUNDARIES[identity]) <= names
        nodes.extend(plan["selectors"])
        databases.update(expected_databases)
        if not expected_databases or identity == "semantic-authority":
            assert plan["configuration"]["original_api_restart"] != (
                "new_application_repository_thread_and_sqlite_reopen"
            )
    assert len(nodes) == len(set(nodes)) == 94
    assert sum(databases.values()) == 27
    assert "runs.db" not in databases
    assert "ranked-birth.db" not in databases
    assert not any(
        "test_full_simulation_preview_uses_saved_clock_and_blocks_unsupported_w52_before_sport"
        in node for node in nodes
    )


def test_collection_command_clears_ambient_quiet_options_to_preserve_exact_node_lines():
    # The repository already has addopts=-q; a second -q hides node IDs.
    nodes = COMPONENTS["semantic-math"]["selectors"]
    assert COLLECT_SECONDS == 120
    assert build_collect_argv(
        "semantic-math", "/usr/bin/python3.11", PurePosixPath("/evidence"),
    ) == [
        "/usr/bin/python3.11", "-m", "pytest", "-o", "addopts=",
        "-q", "--collect-only", *nodes,
    ]


@pytest.mark.parametrize("identity", EXPECTED)
def test_semantic_synthetic_bundle_requires_both_collection_and_execution(tmp_path, identity):
    root, _ = semantic_fixture(tmp_path, identity)
    value = validate_component(root / "result.json", SHA)
    observed = value["verified_observations"]
    expected = list(COMPONENTS[identity]["selectors"])
    assert observed["collection"] == {"collected_nodes": expected, "count": len(expected)}
    assert observed["junit"]["executed_nodes"] == expected
    assert observed["retained_sqlite_counts"] == EXPECTED[identity][1]
    assert len(observed["retained_sqlite"]) == sum(EXPECTED[identity][1].values())
    assert value["release_approved"] is False
    assert "restart" not in observed


@pytest.mark.parametrize("mutation", [
    pytest.param(lambda nodes: nodes[:-1], id="missing"),
    pytest.param(
        lambda nodes: [
            *nodes, "tests/domain/test_calendar_official_ranking.py::test_unrequested",
        ],
        id="extra",
    ),
    pytest.param(lambda nodes: [*nodes, nodes[0]], id="duplicate"),
    pytest.param(
        lambda nodes: [
            "tests/domain/test_calendar_official_ranking.py::test_unrequested", *nodes[1:],
        ],
        id="replace",
    ),
    pytest.param(lambda _nodes: [], id="summary-only"),
    pytest.param(
        lambda _nodes: ["tests/domain/test_calendar_official_ranking.py: 5"],
        id="file-counts",
    ),
    pytest.param(lambda nodes: [nodes[0][:-2], *nodes[1:]], id="truncated"),
])
def test_rehashed_collection_cannot_borrow_a_green_junit_for_different_nodes(tmp_path, mutation):
    root, report = semantic_fixture(tmp_path, "semantic-ranking")
    validate_component(root / "result.json", SHA)
    nodes = list(COMPONENTS["semantic-ranking"]["selectors"])
    changed = mutation(nodes)
    emit(root / "collect.log", collection_bytes(changed, claimed_count=len(nodes)))
    save_report(root, report)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


def test_collection_order_does_not_change_the_exact_declared_set(tmp_path):
    root, report = semantic_fixture(tmp_path, "semantic-ranking")
    nodes = list(reversed(COMPONENTS["semantic-ranking"]["selectors"]))
    emit(root / "collect.log", collection_bytes(nodes))
    save_report(root, report)
    result = validate_component(root / "result.json", SHA)
    assert result["verified_observations"]["collection"]["collected_nodes"] == list(
        COMPONENTS["semantic-ranking"]["selectors"]
    )


@pytest.mark.parametrize("mutation", [
    pytest.param(lambda report: report["commands"].pop(0), id="missing-command"),
    pytest.param(
        lambda report: report["commands"][0]["argv"].extend(["-k", "none"]),
        id="filter",
    ),
    pytest.param(
        lambda report: report["commands"][0]["argv"].remove("--collect-only"),
        id="execute-instead",
    ),
    pytest.param(
        lambda report: report["commands"][0].update(timeout_seconds=600),
        id="timeout",
    ),
    pytest.param(
        lambda report: report["commands"][0].update(returncode=1),
        id="failed-exit",
    ),
    pytest.param(lambda report: report["commands"].reverse(), id="wrong-order"),
    pytest.param(lambda report: report["evidence"].pop("collection"), id="missing-role"),
    pytest.param(
        lambda report: report["evidence"].update(collection={"path": "main.log"}),
        id="wrong-role",
    ),
    pytest.param(
        lambda report: report["commands"][0]["environment_overrides"].update(
            GITHUB_EVENT_NAME="pull_request",
        ),
        id="pr-filter",
    ),
])
def test_rehashed_collection_must_use_the_recorded_exact_command_and_role(tmp_path, mutation):
    root, report = semantic_fixture(tmp_path)
    validate_component(root / "result.json", SHA)
    mutation(report)
    save_report(root, report)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("mutation", ["missing", "skipped"])
def test_correct_collection_does_not_replace_execution_of_every_case(tmp_path, mutation):
    root, report = semantic_fixture(tmp_path, "semantic-ranking")
    validate_component(root / "result.json", SHA)
    nodes = COMPONENTS["semantic-ranking"]["selectors"]
    if mutation == "missing":
        emit(root / "junit.xml", junit_bytes(nodes[:-1]))
    else:
        document = ElementTree.fromstring((root / "junit.xml").read_bytes())
        suite = document.find("testsuite")
        ElementTree.SubElement(suite.find("testcase"), "skipped")
        suite.set("skipped", "1")
        emit(root / "junit.xml", ElementTree.tostring(document, encoding="utf-8"))
    save_report(root, report)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


def test_explicit_pure_contract_rejects_an_unrequested_database(tmp_path):
    root, report = semantic_fixture(tmp_path)
    validate_component(root / "result.json", SHA)
    sqlite_fixture(root / "pytest/unrequested/database.sqlite")
    save_report(root, report)
    with pytest.raises(ValueError, match="SQLite"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "rename"])
def test_rehashed_api_inventory_must_keep_each_declared_fixture(tmp_path, mutation):
    root, report = semantic_fixture(tmp_path, "semantic-creation")
    validate_component(root / "result.json", SHA)
    database = next((root / "pytest").rglob("custom-clock.db"))
    if mutation == "missing":
        database.unlink()
    elif mutation == "duplicate":
        target = root / "pytest/duplicate" / database.name
        target.parent.mkdir()
        shutil.copyfile(database, target)
    else:
        database.rename(database.with_name("unrequested.db"))
    save_report(root, report)
    with pytest.raises(ValueError, match="SQLite"):
        validate_component(root / "result.json", SHA)


def test_allowing_explicit_zero_databases_does_not_weaken_existing_api_contract(tmp_path):
    root, report = component_fixture(tmp_path)
    assert "retained_sqlite_counts" not in COMPONENTS[report["component_id"]]["configuration"]
    validate_component(root / "result.json", SHA)
    for path in (root / "pytest").rglob("*"):
        if path.is_file() and path.suffix in {".db", ".sqlite"}:
            path.unlink()
    save_report(root, report)
    with pytest.raises(ValueError, match="SQLite"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("failure", ["command", "inventory"])
def test_collection_failure_stops_before_main_without_fabricating_runtime_pass(
        tmp_path, monkeypatch, failure):
    output = tmp_path / "component"
    output.mkdir()
    monkeypatch.setattr(
        runner, "source_identity",
        lambda sha: {"tested_sha": sha, "tracked_and_untracked_source_clean": True},
    )
    monkeypatch.setattr(
        runner, "runtime_environment",
        lambda *_: {"system": "Linux", "windows_reference_verified": False},
    )
    run = runner.CalendarComponent(
        component_id="semantic-math", sha=SHA, output=output, note="Synthetic guard",
    )
    monkeypatch.setattr(runner, "source_input", lambda *_: {"path": "input.json"})
    calls = []

    def fail_collection(label, *_):
        calls.append(label)
        if failure == "inventory":
            emit(output / "collect.log", b"33 tests collected; no exact node inventory\n")
            return True
        return False

    monkeypatch.setattr(run, "command", fail_collection)
    assert run.run() == 1
    assert calls == ["collect"]
    assert run.report["status"] == "failed"
    assert run.report["release_approved"] is False
    assert "collect" in run.report["error"].lower()


def test_validated_components_cannot_clear_unimplemented_calendar_release_scope(
        tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.calendar_rows()
    row = run.rows["calendar_semantics"]
    assert row["component_status"] == "passed"
    assert row["evidence_validated"] is True
    assert row["scope_complete"] is False
    assert row["status"] == "blocked"
    assert row["remaining_scope"] == ROW_INCOMPLETE_SCOPE["calendar_semantics"]
    assert {
        "pre_start_calendar_edit_and_post_start_basis_lock",
        "fixed_application_deadlines_across_calendars",
        "annual_world_inputs_use_mapped_calendar_year",
    } <= set(row["remaining_scope"]["remaining_requirements"])
    assert run.completed() is True
    assert run.finish() == 0
    assert run.report["gate"]["evidence_status"] == "incomplete"
    assert run.report["gate"]["release_approved"] is False
    assert run.rows["export_compact"]["status"] == "passed"
    assert all(run.rows[key]["status"] == "blocked" for key in (
        "export_full", "export_custom", "independent_recovery",
    ))


@pytest.mark.parametrize("case", [
    pytest.param(("missing", "pending", "blocked"), id="missing"),
    pytest.param(("failed", "failed", "failed"), id="failed"),
])
def test_missing_or_failed_semantic_evidence_remains_visible_without_approving_other_rows(
        tmp_path, monkeypatch, case):
    state, component_status, row_status = case
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.report["component_results"]["semantic-math"] = {"status": state}
    run.calendar_rows()
    row = run.rows["calendar_semantics"]
    assert row["component_status"] == component_status
    assert row["status"] == row_status
    assert row["evidence_validated"] is False
    assert row["scope_complete"] is False
    assert row["remaining_scope"] == ROW_INCOMPLETE_SCOPE["calendar_semantics"]
    assert run.completed() is False
    assert run.rows["history_scope_corruption"]["status"] == "passed"
    assert run.rows["w80"]["status"] == "passed"
    assert run.rows["calendar_extension"]["status"] == "passed"
    assert run.finish() == 1
    assert run.report["gate"]["evidence_status"] == "incomplete"
    assert run.report["gate"]["release_approved"] is False
