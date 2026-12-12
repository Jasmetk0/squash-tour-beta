"""Focused diagnostic guards; generated test captures never certify product execution."""
from __future__ import annotations

from copy import deepcopy
import json

import pytest

from beta_engine.application.run_container_creation_service import RunContainerCreationService
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.domain.run_revisions import saved_revision_content_hash
from tests.application.test_saved_revision_history import _id_factory, _repository
from tools.release_calendar_import_diagnostic import (
    CASES, ROW_FIELDS, TARGET, CapturedCase, acceptance_status, confirm_request,
    expected_input_bytes, read_signed_rows, require_preserved, saved_calendar,
    source_document, source_registry, validate_source_input, verified_payload,
)
from tools.release_evidence import sha256_file

SCOPE = ("run-one", "branch-one")


@pytest.fixture(scope="module", params=CASES)
def actual_saved_shape(tmp_path_factory, request):
    root = tmp_path_factory.mktemp(request.param)
    source = root / "input.json"
    source.write_bytes(expected_input_bytes())
    database = root / "authority.db"
    repository = _repository(f"sqlite:///{database}")
    RunContainerCreationService(
        repository, _id_factory("run-one", "branch-one", "revision-one", "draft-one"),
    ).create_empty_run(display_name="Diagnostic guard fixture", calendar=TARGET)
    before = {"saved_rows": read_signed_rows(database, SCOPE)}
    packages = RunPackageService(repository)
    document = source_document(source)
    preview = packages.preview(run_id=SCOPE[0], branch_id=SCOPE[1], document=document)
    review = {**preview.model_dump(mode="json"), "preview_fingerprint": preview.preview_fingerprint}
    command = confirm_request(review, request.param)
    applied = packages.confirm(run_id=SCOPE[0], branch_id=SCOPE[1], document=document, **command)
    RunWorkingDraftService(
        repository, _id_factory("revision-two", "audit-one"),
    ).save(run_id=SCOPE[0], branch_id=SCOPE[1], expected_draft_version=applied.draft_version)
    snapshot = {"saved_rows": read_signed_rows(database, SCOPE)}
    repository._engine.dispose()
    return request.param, before, snapshot, review


def reseal(row, payload):
    row["payload_json"] = json.dumps(payload)
    arguments = {key: row[key] for key in ROW_FIELDS[:6]}
    row["content_hash"] = saved_revision_content_hash(
        **arguments, payload_schema_version=row["payload_schema_version"],
        payload=payload, change_summary=json.loads(row["change_summary_json"]),
    )


def test_source_is_explicit_small_unranked_w61_input():
    calendar = source_registry().calendars_by_season["2000/2001"]
    assert calendar.metadata.total_season_weeks == 61
    assert calendar.metadata.season_start_year_week == 1
    assert {event.event_id: event.season_week for event in calendar.events} == {
        "probe-w10": 10, "probe-w58": 58,
    }
    assert all(event.ranking_status.value == "unranked" for event in calendar.events)
    assert all(event.main_draw_size == 2 and event.qualification_draw_size == 0
               for event in calendar.events)
    assert TARGET.weeks_per_year == 52 and TARGET.season_start_year_week == 1


def test_confirmation_uses_actual_review_and_only_explicit_entity_selection(actual_saved_shape):
    case, _, _, review = actual_saved_shape
    original = deepcopy(review)
    request = confirm_request(review, case)
    assert request["expected_preview_fingerprint"] == review["preview_fingerprint"]
    assert request["expected_head_revision_id"] == review["saved_head_revision_id"]
    assert request["expected_draft_version"] == review["draft_version"]
    assert request["expected_state_fingerprint"] == review["current_state_fingerprint"]
    expected = None if case == "full_unresolved" else [
        "calendar-2000-2001/calendar.metadata", "calendar-2000-2001/probe-w10",
    ]
    assert request["selected_entities"] == expected
    assert review == original
    with pytest.raises(ValueError):
        confirm_request(review, "unreviewed")


def test_analysis_reads_real_saved_component_shape(actual_saved_shape):
    case, before, snapshot, _ = actual_saved_shape
    observed = saved_calendar(snapshot, SCOPE)
    expected = {"probe-w10": 10, "probe-w58": 58} if case == "full_unresolved" else {"probe-w10": 10}
    assert observed["events"] == expected
    assert observed["outside_target"] == (["probe-w58"] if case == "full_unresolved" else [])
    assert observed["revision_id"] == "revision-two"
    assert len(observed["content_hash"]) == 64
    require_preserved(before, snapshot)


@pytest.mark.parametrize("damage", ["missing-content", "missing-component", "empty-component",
                                   "missing-state", "bad-state-schema", "foreign-state"])
def test_rehashed_malformed_saved_component_cannot_be_read_as_no_violation(actual_saved_shape, damage):
    _, _, original, _ = actual_saved_shape
    snapshot = deepcopy(original)
    row = snapshot["saved_rows"][-1]
    payload = json.loads(row["payload_json"])
    if damage == "missing-content":
        payload.pop("content")
    elif damage == "missing-component":
        payload["content"].pop("run_package_state")
    else:
        component = payload["content"]["run_package_state"]
        if damage == "empty-component":
            component.clear()
        elif damage == "missing-state":
            component.pop("state")
        elif damage == "bad-state-schema":
            component["state"]["schema_version"] = 999
        else:
            component["state"]["branch_id"] = "other-branch"
    reseal(row, payload)
    with pytest.raises((ValueError, KeyError, TypeError)):
        saved_calendar(snapshot, SCOPE)


@pytest.mark.parametrize("damage", ["foreign-row", "bad-hash", "invalid-json", "missing-column"])
def test_signed_row_scope_hash_and_shape_are_required(actual_saved_shape, damage):
    _, _, original, _ = actual_saved_shape
    row = deepcopy(original["saved_rows"][-1])
    if damage == "foreign-row":
        row["run_id"] = "foreign"
    elif damage == "bad-hash":
        row["content_hash"] = "0" * 64
    elif damage == "invalid-json":
        row["payload_json"] = "{"
    else:
        row.pop("payload_schema_version")
    with pytest.raises((ValueError, KeyError)):
        verified_payload(row, SCOPE)


def test_initial_saved_rows_cannot_be_repaired_or_replaced(actual_saved_shape):
    _, before, original, _ = actual_saved_shape
    after = deepcopy(original)
    after["saved_rows"][0]["change_summary_json"] = '{"changed":true}'
    with pytest.raises(ValueError, match="Previously Saved"):
        require_preserved(before, after)


@pytest.mark.parametrize("damage", ["bytes", "before-hash", "after-hash"])
def test_source_immutability_is_checked_after_rehash(tmp_path, damage):
    path = tmp_path / "input.json"
    path.write_bytes(expected_input_bytes())
    digest = sha256_file(path)
    validate_source_input(path, (digest, digest))
    if damage == "bytes":
        path.write_bytes(path.read_bytes() + b" ")
        digests = (sha256_file(path), sha256_file(path))
    else:
        digests = ("0" * 64, digest) if damage == "before-hash" else (digest, "0" * 64)
    with pytest.raises(ValueError, match="source"):
        validate_source_input(path, digests)


def test_completed_diagnostic_classifies_behavior_separately_and_never_passes_gate():
    observations = {case: {"canon_violation_reproduced": False} for case in CASES}
    assert acceptance_status(observations) == "blocked"
    observations["full_unresolved"]["canon_violation_reproduced"] = True
    assert acceptance_status(observations) == "failed"
    observations.pop("exclude_week58")
    with pytest.raises(ValueError):
        acceptance_status(observations)


@pytest.mark.parametrize("field,value", [
    ("method", "POST"), ("path", "/foreign"), ("request", {"unreviewed": True}),
    ("status", True), ("application_instance", 2),
    ("base_url", "https://example.invalid"), ("finished_at_utc", "2026-12-12T09:00:00+00:00"),
])
def test_synthetic_http_guard_rejects_scope_transport_and_command_changes(field, value):
    record = {
        "id": "probe", "method": "GET", "path": "/scope", "request": None,
        "status": 200, "response": {}, "application_instance": 1,
        "base_url": "http://127.0.0.1:12345",
        "started_at_utc": "2026-12-12T10:00:00+00:00",
        "finished_at_utc": "2026-12-12T10:00:01+00:00", "elapsed_seconds": 1.0,
    }
    record[field] = value
    case = CapturedCase("full_unresolved", {"http": [record]})
    with pytest.raises(ValueError):
        case.request("probe", ("GET", "/scope", None, {200}))
