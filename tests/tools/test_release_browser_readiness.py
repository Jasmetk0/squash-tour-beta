"""Exact empty-Run prerequisite contracts; no browser acceptance is granted."""
from __future__ import annotations

from copy import deepcopy

import pytest

from tools.release_browser_readiness import known_prerequisite_error

pytestmark = pytest.mark.pr_critical
IDENTITIES = {"run_id": "run-1", "branch_id": "branch-1"}
SIMULATION = "/admin/runs/run-1/branches/branch-1/authoritative-simulation/"
POPULATION = "Calendar match requires a fully Saved v2 initial population"
WEEK = "authoritative sporting week state is missing"
CASES = (
    (SIMULATION + "calendar-standalone-match", 409,
     {"code": "calendar_match_state_conflict", "message": POPULATION}),
    (SIMULATION + "calendar-opening-knockout", 409,
     {"code": "calendar_knockout_state_conflict", "message": POPULATION}),
    (SIMULATION + "week-schedule", 409, WEEK),
    (SIMULATION + "week-schedule/preflight", 409,
     {"code": "week_schedule_preflight_conflict", "message": WEEK}),
    (SIMULATION + "week-tournament-lock", 409,
     {"code": "week_tournament_lock_inspection_conflict", "message": WEEK}),
    (SIMULATION + "pre-alpha/fax-entry-validation-policy-gate", 409,
     {"code": "pre_alpha_fax_entry_validation_policy_gate_conflict", "message": WEEK}),
    (SIMULATION + "position", 409,
     {"code": "authoritative_simulation_conflict", "message": WEEK}),
    ("/viewer/runs/run-1/rankings/current", 409,
     {"code": "viewer_official_ranking_unavailable",
      "message": "Viewer Saved Revision has no ranking component"}),
    ("/admin/players/runs/run-1/branches/branch-1/initial-world", 404,
     "'Initial world not found'"),
)


def response(case=CASES[0]) -> dict:
    path, status, detail = case
    return {
        "source": "browser", "method": "GET", "path": path, "status": status,
        "request_body": None, "response_body": {"detail": deepcopy(detail)},
    }


@pytest.mark.parametrize("case", CASES)
def test_exact_production_prerequisite_bodies_are_recognized(case):
    assert known_prerequisite_error(response(case), IDENTITIES)


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("changed", ["message", "code", "extra", "missing"])
def test_known_path_does_not_hide_changed_error_body(case, changed):
    record = response(case)
    detail = record["response_body"]["detail"]
    if changed == "missing":
        record.pop("response_body")
    elif changed == "extra":
        record["response_body"]["extra"] = "unreviewed response"
    elif isinstance(detail, dict):
        detail[changed] = "different prerequisite"
    else:
        record["response_body"]["detail"] = (
            detail + " different prerequisite" if changed == "message"
            else {"code": "generic_conflict", "message": detail}
        )
    assert not known_prerequisite_error(record, IDENTITIES)


@pytest.mark.parametrize("patch", [
    {"method": "POST"}, {"method": "PATCH"}, {"method": "HEAD"}, {"method": "get"},
    {"status": 404}, {"status": 500}, {"status": 200}, {"status": "409"}, {"status": 409.0},
    {"source": "observer_read_only_http"}, {"source": "unknown"},
    {"request_body": {"mutation": True}}, {"failure": "net::ERR_ABORTED"},
    {"failure": None}, {"body_read_error": "invalid JSON"},
    {"path": "/admin/runs/foreign/branches/branch-1/authoritative-simulation/calendar-standalone-match"},
    {"path": "/admin/runs/run-1/branches/foreign/authoritative-simulation/calendar-standalone-match"},
    {"path": SIMULATION + "calendar-standalone-match?run_id=foreign"},
    {"path": SIMULATION + "calendar-standalone-match/extra"},
    {"path": SIMULATION + "unknown"}, {"path": []}, {"path": None},
])
def test_origin_scope_method_status_and_failed_reads_fail_closed(patch):
    record = response()
    record.update(patch)
    assert not known_prerequisite_error(record, IDENTITIES)


@pytest.mark.parametrize("case", CASES[-2:])
def test_non_simulation_routes_bind_to_the_exact_run(case):
    record = response(case)
    record["path"] = record["path"].replace("/run-1/", "/foreign/")
    assert not known_prerequisite_error(record, IDENTITIES)


def test_absent_initial_world_is_one_specific_404_not_a_generic_not_found():
    record = response(CASES[-1])
    record["path"] = record["path"].replace("/branch-1/", "/foreign/")
    assert not known_prerequisite_error(record, IDENTITIES)
    record = response(CASES[-1])
    record["response_body"]["detail"] = "Initial world not found"
    assert not known_prerequisite_error(record, IDENTITIES)
    record = response(CASES[-1])
    record["status"] = 409
    assert not known_prerequisite_error(record, IDENTITIES)


@pytest.mark.parametrize("identities", [
    {}, {"run_id": "run-1"}, {"run_id": "", "branch_id": "branch-1"},
    {"run_id": "run-1", "branch_id": 1}, None,
])
def test_missing_scope_cannot_classify_an_error(identities):
    assert not known_prerequisite_error(response(), identities)


@pytest.mark.parametrize("record", [None, [], "409", {}])
def test_malformed_observations_are_not_prerequisite_evidence(record):
    assert not known_prerequisite_error(record, IDENTITIES)


def test_scope_is_encoded_as_a_whole_identity():
    record = response()
    record["path"] = (
        "/admin/runs/run%2F1/branches/branch%201/authoritative-simulation/"
        "calendar-standalone-match"
    )
    assert known_prerequisite_error(record, {"run_id": "run/1", "branch_id": "branch 1"})
