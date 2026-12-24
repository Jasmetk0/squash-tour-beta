"""Pure evidence validator tests; no product or browser execution is claimed."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import pytest

from tools.release_browser_evidence import (
    API_CODE, AUTHORING_GAP, BLOCKER, DETAIL, INPUT_SCHEMA, REQUIRED_ROLES, SCHEMA, STAGE_ROLES,
    STAGES, validate_manual_pair_report,
)
from tools.release_evidence import artifact, gate_state, json_digest, write_json
from tools.release_browser_readiness import STOCK_CAPABILITY_PATH, STOCK_CAPABILITY_URL

pytestmark = pytest.mark.pr_critical
SHA = "a" * 40


def write_artifact(root: Path, name: str, value: object) -> dict:
    path = root / name
    if isinstance(value, bytes):
        path.write_bytes(value)
    elif isinstance(value, str):
        path.write_text(value, encoding="utf-8")
    else:
        write_json(path, value)
    return artifact(root, path)


def fixture_files(root: Path) -> dict:
    files = {}
    for role in sorted(REQUIRED_ROLES):
        name = role + (".png" if "screenshot" in role else ".txt")
        value = b"PNG test evidence" if "screenshot" in role else "recorded " + role
        files[role] = write_artifact(root, name, value)
    files["run_adoption_dom"] = write_artifact(
        root, "run_adoption_dom.html", "<p>Not ready yet: " + DETAIL + "</p>"
    )
    files["run_players_dom"] = write_artifact(root, "run_players_dom.html", "<p>" + AUTHORING_GAP + "</p>")
    native = {
        "path": "/admin/runs/run-1/branches/branch-1/authoritative-simulation/calendar-standalone-match",
        "status": 409, "body": {"detail": {"code": API_CODE, "message": DETAIL}},
    }
    files["native_inspection"] = write_artifact(root, "native_inspection.json", native)
    history = {
        "run_id": "run-1", "branch_id": "branch-1",
        "saved_head_revision_id": "initial-1",
        "saved_revisions": [{"revision_id": "initial-1", "parent_revision_id": None}],
    }
    for role in ("history_before", "history_after"):
        files[role] = write_artifact(root, role + ".json", history)
    saved = {"revision_id": "initial-1", "parent_revision_id": None, "payload": {"content": {}}}
    for role in ("saved_before", "saved_after"):
        files[role] = write_artifact(root, role + ".json", saved)
    return files


def fixture_input() -> dict:
    return {
        "schema_version": INPUT_SCHEMA,
        "create_run": {"display_name": "Browser fixture"},
        "players": [
            {"player_id": "BROWSER-MANUAL-A", "name": "Browser Manual A"},
            {"player_id": "BROWSER-MANUAL-B", "name": "Browser Manual B"},
        ],
        "seed": 777,
    }


def player_response(authored: dict) -> dict:
    return {**authored, "generation_source": "manual", "manual_override": True, "locked": True}


def fixture_network(root: Path, files: dict, fixture: dict) -> list[dict]:
    responses = [
        {"run_id": "run-1", "viewer_branch_id": "branch-1"},
        *[player_response(player) for player in fixture["players"]],
    ]
    requests = [("/run-containers", 201, fixture["create_run"])]
    requests += [("/admin/players/custom", 200, player) for player in fixture["players"]]
    records = [
        {"method": "POST", "path": path, "status": status, "source": "browser",
         "request_body": payload, "response_body": response}
        for (path, status, payload), response in zip(requests, responses, strict=True)
    ]
    for role, record in zip(("created_run", "created_player_a", "created_player_b"), records, strict=True):
        capture = {key: value for key, value in record.items() if key != "response_body"}
        capture["body"] = record["response_body"]
        files[role] = write_artifact(root, role + ".json", capture)
    native = json.loads((root / files["native_inspection"]["path"]).read_text())
    native.update(method="GET", source="browser", request_body=None)
    files["native_inspection"] = write_artifact(root, "native_inspection.json", native)
    captured_native = {key: value for key, value in native.items() if key != "body"}
    captured_native["response_body"] = native["body"]
    files["network"] = write_artifact(root, "network.json", [*records, captured_native])
    files["registry"] = write_artifact(root, "registry.json", {"players": responses[1:], "audit_events": []})
    return records


@pytest.fixture
def browser_report(tmp_path):
    fixture = fixture_input()
    files = fixture_files(tmp_path)
    mutations = fixture_network(tmp_path, files, fixture)
    configuration = {"browser": "Chromium", "runtime_root": str(tmp_path / "runtime")}
    report = {
        "schema_version": SCHEMA, "expected_sha": SHA, "tested_sha": SHA,
        "probe_status": "completed", "acceptance_status": "blocked",
        "source_before": {"tested_sha": SHA, "tracked_and_untracked_source_clean": True},
        "source_after": {"tested_sha": SHA, "tracked_and_untracked_source_clean": True},
        "input": write_artifact(tmp_path, "input.json", fixture),
        "configuration": configuration, "configuration_sha256": json_digest(configuration),
        "identities": {
            "run_id": "run-1", "branch_id": "branch-1",
            "initial_saved_revision_id": "initial-1",
            "manual_player_ids": [player["player_id"] for player in fixture["players"]],
        },
        "stages": [
            {"id": identity, "status": status,
             "evidence": [files[role] for role in STAGE_ROLES.get(identity, ())]}
            for identity, status in STAGES
        ],
        "blocker": {
            "code": BLOCKER, "http_status": 409, "api_code": API_CODE, "detail": DETAIL,
            "ui_status": "Not ready yet: " + DETAIL,
            "attempted_route": "/admin/runs/run-1/simulate",
            "authoring_route": "/admin/runs/run-1/players",
            "authoring_ui_status": AUTHORING_GAP,
            "manual_player_ids": [player["player_id"] for player in fixture["players"]],
            "initial_saved_unchanged": True,
        },
        "mutations": mutations,
        "artifacts": files, "browser_errors": [], "pageerrors": [], "server_errors": [],
    }
    path = tmp_path / "browser.json"
    write_json(path, report)
    return path, report


def reject(path: Path, report: dict, message: str = "") -> None:
    write_json(path, report)
    with pytest.raises(ValueError, match=message):
        validate_manual_pair_report(path, SHA)


def replace_file(path: Path, report: dict, role: str, value: object) -> None:
    old = report["artifacts"][role]
    replacement = write_artifact(path.parent, old["path"], value)
    report["artifacts"][role] = replacement
    for stage in report["stages"]:
        stage["evidence"] = [
            replacement if ref["path"] == old["path"] else ref
            for ref in stage.get("evidence", [])
        ]


def test_completed_browser_probe_remains_blocked_release_evidence(browser_report):
    path, report = browser_report
    result = validate_manual_pair_report(path, SHA)
    assert result == report
    gate = gate_state([{
        "id": "manual_pair_browser", "required": True,
        "status": result["acceptance_status"],
    }])
    assert gate["evidence_status"] == "incomplete"
    assert gate["outstanding_required_checks"] == ["manual_pair_browser"]
    assert gate["release_approved"] is False


@pytest.mark.parametrize("field,value", [
    ("schema_version", "other.v1"),
    ("probe_status", "failed"),
    ("probe_status", "running"),
    ("acceptance_status", "passed"),
    ("acceptance_status", "skipped"),
    ("acceptance_status", "failed"),
    ("tested_sha", "b" * 40),
    ("expected_sha", "b" * 40),
    ("release_approved", True),
])
def test_foreign_or_successful_claim_cannot_replace_observed_blocker(browser_report, field, value):
    path, report = browser_report
    report[field] = value
    reject(path, report)


@pytest.mark.parametrize("field", [
    "source_before", "source_after", "input", "configuration", "configuration_sha256",
    "identities", "stages", "blocker", "mutations", "artifacts",
    "browser_errors", "pageerrors", "server_errors",
])
def test_missing_required_report_boundary_is_rejected(browser_report, field):
    path, report = browser_report
    report.pop(field)
    reject(path, report)


@pytest.mark.parametrize("when,change", [
    ("source_before", {"tested_sha": "b" * 40}),
    ("source_after", {"tested_sha": "b" * 40}),
    ("source_before", {"tracked_and_untracked_source_clean": False}),
    ("source_after", {"tracked_and_untracked_source_clean": False}),
])
def test_dirty_or_changed_source_invalidates_blocker_evidence(browser_report, when, change):
    path, report = browser_report
    report[when].update(change)
    reject(path, report)


@pytest.mark.parametrize("field", ["browser_errors", "pageerrors", "server_errors"])
def test_unexpected_error_is_not_converted_to_the_known_product_blocker(browser_report, field):
    path, report = browser_report
    report[field] = ["Unexpected response or browser execution error"]
    reject(path, report)


def test_changed_configuration_requires_new_recorded_digest(browser_report):
    path, report = browser_report
    report["configuration"]["browser"] = "Mock browser"
    reject(path, report, "configuration digest")


@pytest.mark.parametrize("role", sorted(REQUIRED_ROLES))
def test_every_required_evidence_role_must_be_present(browser_report, role):
    path, report = browser_report
    report["artifacts"].pop(role)
    reject(path, report, "required artifact roles")


@pytest.mark.parametrize("role", ["database", "registry", "run_adoption_dom", "native_inspection"])
def test_changed_artifact_bytes_cannot_keep_old_evidence_hash(browser_report, role):
    path, report = browser_report
    (path.parent / report["artifacts"][role]["path"]).write_text("changed bytes", encoding="utf-8")
    reject(path, report, "recorded bytes")


def test_input_tampering_is_rejected_even_when_runtime_identity_is_unchanged(browser_report):
    path, report = browser_report
    (path.parent / report["input"]["path"]).write_text("different input", encoding="utf-8")
    reject(path, report, "recorded bytes")


def test_two_roles_cannot_alias_one_file(browser_report):
    path, report = browser_report
    report["artifacts"]["frontend_log"] = report["artifacts"]["backend_log"]
    reject(path, report, "alias one file")


@pytest.mark.parametrize("field,value", [
    ("run_id", ""), ("branch_id", ""), ("initial_saved_revision_id", ""),
    ("manual_player_ids", ["OTHER-A", "OTHER-B"]),
    ("manual_player_ids", ["BROWSER-MANUAL-A", "BROWSER-MANUAL-A"]),
])
def test_observed_run_and_pair_identities_are_required(browser_report, field, value):
    path, report = browser_report
    report["identities"][field] = value
    reject(path, report)


@pytest.mark.parametrize("index", range(len(STAGES)))
def test_each_stage_status_is_bound_to_the_executed_partial_journey(browser_report, index):
    path, report = browser_report
    stage = report["stages"][index]
    stage["status"] = "pending" if stage["status"] == "passed" else "passed"
    reject(path, report, "stage claims")


def test_reordered_or_missing_stages_do_not_hide_unexecuted_restart(browser_report):
    path, report = browser_report
    report["stages"] = report["stages"][1:]
    reject(path, report, "stage chain")


@pytest.mark.parametrize("index", [0, 1, 2])
def test_completed_or_blocked_stage_requires_direct_capture_evidence(browser_report, index):
    path, report = browser_report
    report["stages"][index]["evidence"] = []
    reject(path, report, "direct DOM")


def test_pending_restart_cannot_borrow_completed_stage_evidence(browser_report):
    path, report = browser_report
    report["stages"][5]["evidence"] = [report["artifacts"]["backend_log"]]
    reject(path, report, "Unexecuted gameplay")


def test_hidden_api_mutation_is_not_accepted_as_browser_setup(browser_report):
    path, report = browser_report
    report["mutations"].append({
        "method": "POST", "path": "/initial-world/adopt", "status": 200,
        "request_body": {"players": ["BROWSER-MANUAL-A", "BROWSER-MANUAL-B"]},
    })
    reject(path, report, "mutation count")


@pytest.mark.parametrize("change", [
    {"method": "PATCH"}, {"path": "/admin/players/initial-pool/generate"},
    {"status": 500}, {"request_body": {"player_id": "different"}},
])
def test_unreviewed_mutation_or_changed_manual_input_cannot_substitute(browser_report, change):
    path, report = browser_report
    report["mutations"][1].update(change)
    reject(path, report, "Browser mutation")


@pytest.mark.parametrize("field,value", [
    ("code", "OTHER_FAILURE"), ("http_status", 500), ("api_code", "other_conflict"),
    ("detail", "Network failed"), ("ui_status", "Generic loading error"),
    ("manual_player_ids", ["OTHER-A", "OTHER-B"]), ("initial_saved_unchanged", False),
    ("attempted_route", ""),
])
def test_unknown_or_unobserved_blocker_is_not_a_completed_diagnostic(browser_report, field, value):
    path, report = browser_report
    report["blocker"][field] = value
    reject(path, report)


@pytest.mark.parametrize("change", [
    {"status": 200}, {"path": "/admin/runs/foreign/branches/branch-1/authoritative-simulation/calendar-standalone-match"},
    {"body": {"detail": {"code": API_CODE, "message": "different error"}}},
])
def test_raw_http_evidence_must_substantiate_blocker_even_after_rehash(browser_report, change):
    path, report = browser_report
    raw = json.loads((path.parent / report["artifacts"]["native_inspection"]["path"]).read_text())
    raw.update(change)
    replace_file(path, report, "native_inspection", raw)
    reject(path, report)


def test_rehashed_dom_without_blocker_cannot_support_a_visible_ui_claim(browser_report):
    path, report = browser_report
    replace_file(path, report, "run_adoption_dom", "<h1>Something else</h1>")
    reject(path, report, "Saved DOM")


def test_rehashed_history_change_cannot_hide_implicit_save(browser_report):
    path, report = browser_report
    replace_file(path, report, "history_after", {
        "saved_head_revision_id": "new-implicit-save",
        "saved_revisions": [{"revision_id": "initial-1"}, {"revision_id": "new-implicit-save"}],
    })
    reject(path, report, "history changed")


@pytest.mark.parametrize("history", [
    {}, {"saved_head_revision_id": "foreign", "saved_revisions": []},
    {"saved_head_revision_id": "initial-1", "saved_revisions": []},
    {"saved_head_revision_id": "initial-1", "saved_revisions": [{"revision_id": "foreign"}]},
])
def test_equal_rehashed_history_still_must_identify_the_initial_save(browser_report, history):
    path, report = browser_report
    replace_file(path, report, "history_before", history)
    replace_file(path, report, "history_after", deepcopy(history))
    reject(path, report)


@pytest.mark.parametrize("saved", [
    {"revision_id": "foreign", "parent_revision_id": None, "payload": {"content": {}}},
    {"revision_id": "initial-1", "payload": {"content": {}}},
    {"revision_id": "initial-1", "parent_revision_id": "another-save", "payload": {"content": {}}},
    {"revision_id": "initial-1", "parent_revision_id": None, "payload": {"content": {"already_populated": True}}},
])
def test_equal_rehashed_saved_details_must_still_be_empty_and_parentless(browser_report, saved):
    path, report = browser_report
    replace_file(path, report, "saved_before", saved)
    replace_file(path, report, "saved_after", deepcopy(saved))
    reject(path, report)


def test_changed_rehashed_saved_detail_cannot_hide_mutation(browser_report):
    path, report = browser_report
    replace_file(path, report, "saved_after", {
        "revision_id": "initial-1", "parent_revision_id": None,
        "payload": {"content": {"unreviewed_change": True}},
    })
    reject(path, report, "Saved detail changed")


@pytest.mark.parametrize("field", ["run_id", "branch_id"])
def test_equal_rehashed_history_cannot_belong_to_another_scope(browser_report, field):
    path, report = browser_report
    history = json.loads((path.parent / report["artifacts"]["history_before"]["path"]).read_text())
    history[field] = "foreign"
    replace_file(path, report, "history_before", history)
    replace_file(path, report, "history_after", deepcopy(history))
    reject(path, report, "another Run/Branch")


def test_relative_report_path_keeps_correct_artifact_root(browser_report, monkeypatch):
    path, report = browser_report
    monkeypatch.chdir(path.parent)
    assert validate_manual_pair_report(Path(path.name), SHA) == report


def json_role(path: Path, report: dict, role: str):
    return json.loads((path.parent / report["artifacts"][role]["path"]).read_text())


@pytest.mark.parametrize("change", ["extra_write", "changed_payload", "missing_write", "observer_write"])
def test_rehashed_network_cannot_disagree_with_claimed_ui_writes(browser_report, change):
    path, report = browser_report
    network = json_role(path, report, "network")
    if change == "extra_write":
        network.append({**network[0], "path": "/admin/hidden-adoption"})
    elif change == "changed_payload":
        network[1]["request_body"]["name"] = "Changed real request"
    elif change == "missing_write":
        network.pop(1)
    else:
        network[1]["source"] = "observer_read_only_http"
    replace_file(path, report, "network", network)
    reject(path, report)


@pytest.mark.parametrize("status", [400, 404, 422, 500])
def test_unexpected_raw_http_errors_cannot_hide_behind_empty_error_arrays(browser_report, status):
    path, report = browser_report
    network = json_role(path, report, "network")
    network.append({
        "method": "GET", "path": "/unexpected-operation", "status": status,
        "source": "browser", "request_body": None,
    })
    replace_file(path, report, "network", network)
    reject(path, report, "unexpected HTTP")


def test_failed_raw_request_cannot_be_a_known_product_blocker(browser_report):
    path, report = browser_report
    network = json_role(path, report, "network")
    network.append({
        "method": "GET", "path": "/api", "status": 0, "source": "browser",
        "failure": "connection refused",
    })
    replace_file(path, report, "network", network)
    reject(path, report, "request failed")


def test_rehashed_browser_response_cannot_disagree_with_raw_network(browser_report):
    path, report = browser_report
    capture = json_role(path, report, "created_player_a")
    capture["body"]["name"] = "Different returned name"
    replace_file(path, report, "created_player_a", capture)
    reject(path, report, "differs from network")


@pytest.mark.parametrize("change", ["missing", "extra", "modified"])
def test_rehashed_registry_must_contain_exact_persisted_pair(browser_report, change):
    path, report = browser_report
    registry = json_role(path, report, "registry")
    if change == "missing":
        registry["players"].pop()
    elif change == "extra":
        registry["players"].append({**registry["players"][0], "player_id": "EXTRA"})
    else:
        registry["players"][0]["name"] = "Changed persisted name"
    replace_file(path, report, "registry", registry)
    reject(path, report, "Registry|registry")


def test_rehashed_network_and_capture_still_must_match_authored_profile(browser_report):
    path, report = browser_report
    network = json_role(path, report, "network")
    network[1]["response_body"]["name"] = "Changed result"
    capture = json_role(path, report, "created_player_a")
    capture["body"] = network[1]["response_body"]
    report["mutations"][1]["response_body"] = network[1]["response_body"]
    replace_file(path, report, "network", network)
    replace_file(path, report, "created_player_a", capture)
    reject(path, report, "authored input")


def test_rehashed_run_capture_and_network_cannot_change_report_scope(browser_report):
    path, report = browser_report
    network = json_role(path, report, "network")
    network[0]["response_body"]["viewer_branch_id"] = "foreign"
    capture = json_role(path, report, "created_run")
    capture["body"] = network[0]["response_body"]
    report["mutations"][0]["response_body"] = network[0]["response_body"]
    replace_file(path, report, "network", network)
    replace_file(path, report, "created_run", capture)
    reject(path, report, "observed Run/Branch")


def test_native_http_artifact_requires_an_actual_matching_browser_response(browser_report):
    path, report = browser_report
    network = json_role(path, report, "network")
    network[-1]["source"] = "observer_read_only_http"
    replace_file(path, report, "network", network)
    reject(path, report, "unexpected HTTP")


def test_observed_empty_run_prerequisites_remain_blocked_not_accepted(browser_report):
    path, report = browser_report
    network = json_role(path, report, "network")
    prefix = network[-1]["path"].rsplit("/", 1)[0] + "/"
    missing = "authoritative sporting week state is missing"
    cases = (
        ("calendar-opening-knockout", {"code": "calendar_knockout_state_conflict", "message": DETAIL}),
        ("week-schedule", missing),
        ("week-schedule/preflight", {"code": "week_schedule_preflight_conflict", "message": missing}),
        ("week-tournament-lock", {"code": "week_tournament_lock_inspection_conflict", "message": missing}),
        ("pre-alpha/fax-entry-validation-policy-gate",
         {"code": "pre_alpha_fax_entry_validation_policy_gate_conflict", "message": missing}),
        ("position", {"code": "authoritative_simulation_conflict", "message": missing}),
    )
    for suffix, detail in cases:
        network.append({"method": "GET", "path": prefix + suffix, "status": 409,
                        "source": "browser", "request_body": None, "response_body": {"detail": detail}})
    report["observed_prerequisite_reads"] = network[3:]
    replace_file(path, report, "network", network)
    write_json(path, report)
    assert validate_manual_pair_report(path, SHA)["acceptance_status"] == "blocked"


def test_prerequisite_summary_cannot_omit_actual_raw_observations(browser_report):
    path, report = browser_report
    report["observed_prerequisite_reads"] = []
    reject(path, report, "prerequisites differ")


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_aborted_writes_never_disappear_from_browser_evidence(browser_report, method):
    path, report = browser_report
    network = json_role(path, report, "network")
    network.append({
        "method": method, "path": "/hidden-mutation", "status": None,
        "source": "browser", "failure": "net::ERR_ABORTED",
    })
    replace_file(path, report, "network", network)
    reject(path, report, "aborted writes")


def test_read_navigation_abort_does_not_replace_required_browser_captures(browser_report):
    path, report = browser_report
    network = json_role(path, report, "network")
    network.append({
        "method": "GET", "path": "/old-page-read", "status": None,
        "source": "browser", "failure": "net::ERR_ABORTED",
    })
    replace_file(path, report, "network", network)
    write_json(path, report)
    assert validate_manual_pair_report(path, SHA)["acceptance_status"] == "blocked"
    replace_file(path, report, "network", network[:-2] + [network[-1]])
    reject(path, report, "not captured from a browser")


@pytest.mark.parametrize("field,value", [
    ("authoring_route", "/admin/runs/foreign/players"),
    ("attempted_route", "/admin/runs/foreign/simulate"),
    ("authoring_ui_status", "Loading"),
])
def test_native_readiness_alone_does_not_prove_the_missing_manual_authoring_bridge(browser_report, field, value):
    path, report = browser_report
    report["blocker"][field] = value
    reject(path, report)


def test_rehashed_players_dom_requires_the_direct_missing_authoring_statement(browser_report):
    path, report = browser_report
    replace_file(path, report, "run_players_dom", "<h1>Players are ready</h1>")
    reject(path, report, "Run Players DOM")


def test_recorded_dom_text_can_span_real_markup_without_weakening_blocker(browser_report):
    path, report = browser_report
    replace_file(path, report, "run_players_dom",
                 "<p><strong>Create and Import:</strong> not yet connected\n"
                 "to canonical Working Draft</p>")
    write_json(path, report)
    assert validate_manual_pair_report(path, SHA)["acceptance_status"] == "blocked"


@pytest.mark.parametrize("role,message", [
    ("run_players_dom", AUTHORING_GAP),
    ("run_adoption_dom", DETAIL),
])
def test_script_text_cannot_substitute_for_observed_document_statement(browser_report, role, message):
    path, report = browser_report
    replace_file(path, report, role, "<script>" + message + "</script><p>Unrelated UI</p>")
    reject(path, report, "DOM")


def stock_capability_read():
    return {
        "method": "GET", "source": "browser", "path": STOCK_CAPABILITY_PATH,
        "url": STOCK_CAPABILITY_URL, "status": 404, "request_body": None,
        "response_text": "",
    }


def test_observed_stock_gen2_absence_remains_blocked_release_evidence(browser_report):
    path, report = browser_report
    network = json_role(path, report, "network")
    observed = stock_capability_read()
    network.append(observed)
    report["observed_stock_gen2_capability_reads"] = [observed]
    replace_file(path, report, "network", network)
    write_json(path, report)
    assert validate_manual_pair_report(path, SHA)["acceptance_status"] == "blocked"
    report["observed_stock_gen2_capability_reads"] = []
    reject(path, report, "capability reads differ")


@pytest.mark.parametrize("patch", [
    {"status": 200}, {"status": 500}, {"response_text": "unexpected"},
    {"url": "http://127.0.0.1:8001/admin/gen2/capabilities"}, {"method": "POST"},
    {"failure": "net::ERR_ABORTED", "status": None},  # contradictory completed body
])
def test_invalid_stock_gen2_response_cannot_be_approved_by_summary(browser_report, patch):
    path, report = browser_report
    network = json_role(path, report, "network")
    observed = {**stock_capability_read(), **patch}
    network.append(observed)
    report["observed_stock_gen2_capability_reads"] = [observed]
    replace_file(path, report, "network", network)
    reject(path, report, "Unexpected stock Gen II capability response")



def test_stock_gen2_aborted_navigation_get_requires_completed_absence(browser_report):
    path, report = browser_report
    network = json_role(path, report, "network")
    observed = stock_capability_read()
    aborted = {key: value for key, value in observed.items()
               if key not in {"request_body", "response_text"}}
    aborted.update(status=None, failure="net::ERR_ABORTED")
    network.append(aborted)
    report["observed_stock_gen2_capability_reads"] = []
    replace_file(path, report, "network", network)
    reject(path, report, "lacks completed absence response")

    network.append(observed)
    report["observed_stock_gen2_capability_reads"] = [observed]
    replace_file(path, report, "network", network)
    write_json(path, report)
    assert validate_manual_pair_report(path, SHA)["acceptance_status"] == "blocked"


@pytest.mark.parametrize("patch", [
    {"method": "POST"}, {"failure": "net::ERR_FAILED"}, {"status": 404},
    {"url": "http://127.0.0.1:8001/admin/gen2/capabilities"},
    {"request_body": {}}, {"source": "observer_read_only_http"},
])
def test_stock_gen2_bad_abort_fails_even_with_completed_response(browser_report, patch):
    path, report = browser_report
    network = json_role(path, report, "network")
    observed = stock_capability_read()
    aborted = {key: value for key, value in observed.items()
               if key not in {"request_body", "response_text"}}
    aborted.update(status=None, failure="net::ERR_ABORTED")
    aborted.update(patch)
    network.extend([aborted, observed])
    report["observed_stock_gen2_capability_reads"] = [observed]
    replace_file(path, report, "network", network)
    reject(path, report, "Unexpected stock Gen II capability response")
