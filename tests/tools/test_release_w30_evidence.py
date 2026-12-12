"""Adversarial checks of retained W30 evidence, without running a production season."""
from copy import deepcopy
import json

import pytest

from tests.tools.w30_evidence_fixture import SHA, W30Fixture
from tools.release_w30_evidence import validate_w30_report

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def evidence(tmp_path):
    return W30Fixture(tmp_path)


def rejected(evidence, match=None):
    with pytest.raises(ValueError, match=match):
        validate_w30_report(evidence.path, SHA)


def test_complete_contract_remains_evidence_only(evidence):
    report = validate_w30_report(evidence.path, SHA)
    assert report["status"] == "passed"
    assert report["release_approved"] is False
    assert len(report["moments"]) == 31
    assert len(report["boundaries"]) == 30


@pytest.mark.parametrize("field,value", [
    ("tested_sha", "b" * 40), ("expected_sha", "b" * 40),
    ("status", "running"), ("release_approved", True),
    ("source_mode", "mocked"), ("schema_version", "unknown"),
])
def test_rejects_foreign_or_unfinished_envelope(evidence, field, value):
    evidence.report[field] = value
    evidence.persist()
    rejected(evidence)


def test_rejects_abbreviated_expected_sha(evidence):
    with pytest.raises(ValueError):
        validate_w30_report(evidence.path, SHA[:7])


@pytest.mark.parametrize("name", ["source_before", "source_after"])
def test_both_source_checks_must_be_clean(evidence, name):
    evidence.report[name]["tracked_and_untracked_source_clean"] = False
    evidence.persist()
    rejected(evidence, "clean")


@pytest.mark.parametrize("state", ["pending", "skipped", "blocked", "failed"])
def test_report_success_cannot_mask_unexecuted_stage(evidence, state):
    evidence.report["checks"]["all_weeks"]["status"] = state
    evidence.persist()
    rejected(evidence, "did not pass")


def test_fixture_width_cannot_be_substituted(evidence):
    evidence.replace_body(
        evidence.report["input"], lambda value: value["create_run"]["calendar"].update(weeks_per_year=52)
    )
    rejected(evidence, "reviewed fixture")


def test_fixture_cannot_bypass_turn_pro_policy(evidence):
    evidence.replace_body(
        evidence.report["input"], lambda value: value["lifecycle_policy"].update(tour_entry_rule="legacy")
    )
    rejected(evidence, "reviewed fixture")


def test_effective_configuration_digest_is_required(evidence):
    evidence.report["configuration_sha256"] = "0" * 64
    evidence.persist()
    rejected(evidence, "configuration changed")


def test_all_thirty_observations_are_required(evidence):
    del evidence.report["moments"][12]
    evidence.persist()
    rejected(evidence, "All 30 weeks")


def test_reordered_week_is_rejected(evidence):
    evidence.report["moments"][11], evidence.report["moments"][12] = (
        evidence.report["moments"][12], evidence.report["moments"][11]
    )
    evidence.persist()
    rejected(evidence, "out of order")


def test_claimed_week_cannot_replace_different_observation(evidence):
    reference = evidence.report["moments"][11]["inspection"]
    evidence.replace_body(reference, lambda value: value["state"]["week"].update(week=13))
    rejected(evidence, "skipped")


def test_early_season_closure_is_rejected(evidence):
    evidence.report["boundaries"][15]["kind"] = "season"
    evidence.persist()
    rejected(evidence, "early season closure")


def test_missing_transition_is_rejected(evidence):
    del evidence.report["boundaries"][8]
    evidence.persist()
    rejected(evidence, "30 transitions")


def test_transition_requires_reviewed_explicit_confirmation(evidence):
    reference = evidence.report["boundaries"][3]["request"]
    evidence.replace_body(reference, lambda value: value.update(explicit_confirmation=False))
    rejected(evidence, "explicit confirmation")


def test_save_receipt_cannot_point_to_another_parent(evidence):
    reference = evidence.report["boundaries"][3]["save"]
    evidence.replace_body(
        reference, lambda value: value["saved_revision"].update(parent_revision_id="foreign")
    )
    rejected(evidence, "transition source")


def test_unsaved_week_cannot_count_as_observation(evidence):
    reference = evidence.report["moments"][7]["inspection"]
    evidence.replace_body(reference, lambda value: value.update(saved=False))
    rejected(evidence, "explicitly Saved")


def test_actual_rallies_cannot_be_replaced_by_a_count(evidence):
    evidence.replace_body(
        evidence.roles["opening_played"],
        lambda value: value["knockout"]["matches"][0]["result"]["rally_log"].update(events=[]),
    )
    rejected(evidence, "actual MatchEngine rally events")


def test_fake_match_winner_outside_actual_opponents_is_rejected(evidence):
    evidence.replace_body(
        evidence.roles["opening_played"],
        lambda value: value["knockout"]["matches"][0]["result"].update(winner_player_id="foreign"),
    )
    rejected(evidence, "actual input opponents")


def test_cup_requires_all_three_played_matches(evidence):
    evidence.replace_body(
        evidence.roles["cup_inspection"],
        lambda value: value["edition_evidence"]["release-w30-cup"]["matches"].pop(),
    )
    rejected(evidence, "three matches")


def test_published_ranking_must_match_actual_cup_awards(evidence):
    def alter(value):
        value["selected"]["last_week_published_ranking"]["top_players"][0]["points"] = 999

    evidence.replace_roles(("season_before", "season_after"), alter)
    rejected(evidence, "Published ranking differs")


def test_both_cold_restarts_are_required(evidence):
    evidence.report["restart_events"].pop()
    evidence.persist()
    rejected(evidence, "Both W30")


def test_same_pid_cannot_prove_new_os_process(evidence):
    evidence.report["processes"][1]["pid"] = evidence.report["processes"][0]["pid"]
    evidence.persist()
    rejected(evidence, "same OS process")


def test_process_wait_must_complete(evidence):
    evidence.report["processes"][0]["wait_succeeded"] = False
    evidence.persist()
    rejected(evidence, "termination did not complete")


def test_windows_terminateprocess_exit_one_is_valid(evidence):
    for process in evidence.report["processes"]:
        process.update(platform="win32", termination_method="TerminateProcess",
                       returncode=1, database_path="C:\\fixture\\acceptance.sqlite")
    for event in evidence.report["restart_events"]:
        event["database_path"] = "C:\\fixture\\acceptance.sqlite"
    evidence.persist()
    assert validate_w30_report(evidence.path, SHA)["release_approved"] is False


def test_overlapping_os_processes_are_rejected(evidence):
    evidence.report["processes"][1]["started_at_utc"] = evidence.report["processes"][0]["started_at_utc"]
    evidence.persist()
    rejected(evidence, "old process stopped")


def test_processes_must_open_the_same_physical_database(evidence):
    evidence.report["processes"][1]["database_path"] += ".other"
    evidence.persist()
    rejected(evidence, "different SQLite inputs")


def test_foreign_process_http_origin_is_rejected(evidence):
    reference = evidence.trace[0]["record"]
    record = evidence.read(reference)
    record["url"] = "http://127.0.0.1:9999/run-containers"
    reference.update(evidence.write(reference["path"], record))
    evidence.persist()
    rejected(evidence, "foreign process origin")


def test_http_trace_cannot_return_to_a_stopped_process(evidence):
    phase_two = next(index for index, row in enumerate(evidence.trace) if row["process_index"] == 2)
    evidence.trace[phase_two], evidence.trace[phase_two - 1] = evidence.trace[phase_two - 1], evidence.trace[phase_two]
    evidence.persist()
    rejected(evidence, "terminated process")


def test_changed_replay_after_restart_is_rejected(evidence):
    reference = evidence.roles["cup_replay_after"]
    value = evidence.read(reference)
    value["winner_player_id"] = "p2"
    reference.update(evidence.write(reference["path"], value))
    evidence.persist()
    rejected(evidence, "historical replay")


def test_crossed_history_owner_is_rejected(evidence):
    evidence.replace_roles(
        ("history_before", "history_after"), lambda value: value.update(run_id="another-run")
    )
    rejected(evidence, "another Run/Branch")


def test_crossed_history_parent_is_rejected(evidence):
    evidence.replace_roles(
        ("history_before", "history_after"),
        lambda value: value["saved_revisions"][4].update(parent_revision_id="foreign"),
    )
    rejected(evidence, "parent chain")


def test_paginated_history_cannot_claim_completeness(evidence):
    evidence.replace_roles(
        ("history_before", "history_after"), lambda value: value.update(has_more_older=True)
    )
    rejected(evidence, "truncated by pagination")


def test_materialized_saved_payload_is_required(evidence):
    evidence.replace_roles(
        ("saved_before", "saved_after"), lambda value: value["payload"].update(content={})
    )
    rejected(evidence, "materialized Saved component")


def test_saved_policy_cannot_fall_back_to_legacy_entry(evidence):
    def alter(value):
        value["payload"]["content"]["player_lifecycle"]["states"][0]["policy"]["tour_entry_rule"] = "legacy"

    evidence.replace_roles(("saved_before", "saved_after"), alter)
    rejected(evidence, "v87 policy")


def test_original_sporting_saved_must_remain_immutable(evidence):
    evidence.replace_body(
        evidence.roles["opening_revision_after"],
        lambda value: value["payload"]["content"]["calendar_standalone_match"]["state"].update(matches=[]),
    )
    rejected(evidence, "original sporting Saved")


def test_historical_materialized_hash_must_match_the_index(evidence):
    evidence.replace_roles(
        ("saved_before", "saved_after"), lambda value: value.update(content_hash="x" * 64)
    )
    rejected(evidence, "hash differs")


def test_changed_file_bytes_are_rejected_before_claims(evidence):
    path = evidence.root / evidence.roles["opening_played"]["path"]
    path.write_text("{}\n", encoding="utf-8")
    rejected(evidence, "artifact bytes changed")


def test_copied_source_world_bytes_are_verified(evidence):
    process = evidence.report["processes"][1]
    manifest = evidence.read(process["source_files"])
    target = evidence.root / process["label"] / manifest["files"][0]["path"]
    target.write_bytes(b"changed")
    rejected(evidence, "source file changed")


def test_missing_artifact_cannot_be_hidden_by_passed_checks(evidence):
    del evidence.report["artifacts"]["opening_revision_after"]
    evidence.persist()
    rejected(evidence, "required artifact roles")


def test_sqlite_head_must_match_the_observed_final_save(evidence):
    evidence.report["identities"]["saved_revision_id"] = "foreign"
    evidence.persist()
    rejected(evidence)


def test_report_requires_valid_json_object(evidence):
    evidence.path.write_text(json.dumps([]), encoding="utf-8")
    rejected(evidence, "not an object")


def test_reference_traversal_is_rejected(evidence):
    reference = deepcopy(evidence.report["input"])
    reference["path"] = "../outside.json"
    evidence.report["input"] = reference
    evidence.persist()
    rejected(evidence)


ADOPTION = "/admin/players/runs/test-run/branches/test-branch/initial-world/calendar-adoption"


@pytest.mark.parametrize("key,value", [
    ("world_package_id", "other-world"), ("seed", 803), ("min_age", 5), ("max_age", 20),
])
def test_actual_adoption_cannot_be_relabelled_as_reviewed_input(evidence, key, value):
    evidence.edit_capture(
        ADOPTION + "/preview", lambda record: record["request"]["generation"].update({key: value})
    )
    evidence.edit_capture(
        ADOPTION, lambda record: record["request"]["review"]["generation"].update({key: value})
    )
    rejected(evidence, "Actual adoption input differs: generation")


def test_actual_adoption_policy_must_match_reviewed_input(evidence):
    evidence.edit_capture(
        ADOPTION + "/preview",
        lambda record: record["request"]["lifecycle_policy"].update(tour_entry_rule="legacy"),
    )
    rejected(evidence, "Actual adoption input differs: lifecycle_policy")


def test_actual_adoption_confirmation_must_match_its_preview(evidence):
    evidence.edit_capture(
        ADOPTION, lambda record: record["request"]["review"]["generation"].update(seed=999)
    )
    rejected(evidence, "confirmation changed the reviewed input")


def test_actual_adoption_result_must_match_materialized_saved(evidence):
    evidence.edit_capture(
        ADOPTION, lambda record: record["response"]["state"]["players"][0].update(player_id="foreign")
    )
    rejected(evidence, "Materialized adoption differs")


def test_actual_adoption_posts_cannot_be_omitted(evidence):
    evidence.trace[:] = [row for row in evidence.trace if row["path"] != ADOPTION + "/preview"]
    evidence.persist()
    rejected(evidence, "exactly one raw HTTP operation")


@pytest.mark.parametrize("entrants", [
    ["p1", "p1", "p3", "p4"], ["p1", "p2", "p3", "foreign"],
])
def test_opening_entrants_are_the_four_actual_players(evidence, entrants):
    route = evidence.authority + "/calendar-opening-knockout/simulate"
    evidence.edit_capture(route, lambda record: record["request"].update(entrant_ids=entrants))
    rejected(evidence, "Opening entrants")


def test_opening_semifinals_cannot_reuse_one_loser(evidence):
    def alter(value):
        match = value["knockout"]["matches"][1]
        match["input_context"]["player_b"]["player"]["player_id"] = "p2"
        match["result"]["loser_player_id"] = "p2"

    evidence.replace_body(evidence.roles["opening_played"], alter)
    rejected(evidence, "Opening semifinals repeat")


@pytest.mark.parametrize("opponent,message", [
    ("foreign", "outside the actual population"), ("p2", "Cup semifinals repeat"),
])
def test_cup_semifinals_require_actual_disjoint_opponents(evidence, opponent, message):
    def alter(value):
        matches = value["edition_evidence"]["release-w30-cup"]["matches"]
        matches[1]["player_b_id"] = opponent

    evidence.replace_body(evidence.roles["cup_inspection"], alter)
    rejected(evidence, message)


def test_cup_final_requires_the_two_actual_semifinal_winners(evidence):
    def alter(value):
        matches = value["edition_evidence"]["release-w30-cup"]["matches"]
        matches[-1]["player_b_id"] = "p4"

    evidence.replace_body(evidence.roles["cup_inspection"], alter)
    rejected(evidence, "Cup final did not use")
