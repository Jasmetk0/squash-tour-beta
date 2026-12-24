"""Focused diagnostic guards; generated test captures never certify product execution."""
from __future__ import annotations

import gc
import json
import shutil
import sqlite3
from copy import deepcopy

import pytest

from beta_engine.application.run_container_creation_service import (
    RunContainerCreationService,
)
from beta_engine.application.run_package_service import (
    RunPackageConflictError,
    RunPackageService,
)
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.domain.run_packages import RunPackageState, entity_content_fingerprint
from beta_engine.domain.run_revisions import saved_revision_content_hash
from tests.application.test_saved_revision_history import _id_factory, _repository
from tools.release_calendar_import_diagnostic import (
    CASES,
    ROW_FIELDS,
    TARGET,
    CapturedCase,
    acceptance_status,
    confirm_request,
    expected_input_bytes,
    read_evidence_signed_rows,
    read_signed_rows,
    require_preserved,
    saved_calendar,
    source_document,
    source_registry,
    validate_source_input,
    verified_payload,
)
from tools.release_evidence import artifact, sha256_file

# Keep these evidence contracts in the existing focused PR-critical selection.
pytestmark = pytest.mark.pr_critical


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
    before_draft = repository.get_viewer_branch_working_draft(run_id=SCOPE[0], branch_id=SCOPE[1])
    packages = RunPackageService(repository)
    document = source_document(source)
    preview = packages.preview(run_id=SCOPE[0], branch_id=SCOPE[1], document=document)
    review = {**preview.model_dump(mode="json"), "preview_fingerprint": preview.preview_fingerprint}
    command = confirm_request(review, request.param)
    if request.param == "full_unresolved":
        assert "calendar-2000-2001/probe-w58" in preview.invalid
        assert "calendar-2000-2001/probe-w58:incompatible_run_calendar" in preview.conflicts
        assert "calendar-2000-2001/probe-w10" not in preview.invalid
        assert "calendar-2000-2001/calendar.metadata" not in preview.invalid
        with pytest.raises(RunPackageConflictError, match="incompatible with the Run calendar"):
            packages.confirm(run_id=SCOPE[0], branch_id=SCOPE[1], document=document, **command)
        assert read_signed_rows(database, SCOPE) == before["saved_rows"]
        assert (
            repository.get_viewer_branch_working_draft(run_id=SCOPE[0], branch_id=SCOPE[1])
            == before_draft
        )
    else:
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
    case, before, snapshot, review = actual_saved_shape
    require_preserved(before, snapshot)
    if case == "full_unresolved":
        assert snapshot == before
        assert review["invalid"] == ["calendar-2000-2001/probe-w58"]
        assert review["conflicts"] == ["calendar-2000-2001/probe-w58:incompatible_run_calendar"]
        with pytest.raises(ValueError, match="lacks the Package component"):
            saved_calendar(snapshot, SCOPE)
        return
    observed = saved_calendar(snapshot, SCOPE)
    assert observed["events"] == {"probe-w10": 10}
    assert observed["outside_target"] == []
    assert observed["revision_id"] == "revision-two"
    assert len(observed["content_hash"]) == 64


# A rejected import has no Saved Package to tamper with. Restrict collection
# to the successful exclusion case, rather than collecting non-applicable skips.
@pytest.mark.parametrize("actual_saved_shape", ["exclude_week58"], indirect=True)
def test_saved_calendar_still_reports_illicit_outside_target_event(actual_saved_shape):
    case, _, original, _ = actual_saved_shape
    assert case == "exclude_week58"
    snapshot = deepcopy(original)
    row = snapshot["saved_rows"][-1]
    payload = json.loads(row["payload_json"])
    component = payload["content"]["run_package_state"]
    state_dict = component["state"]
    entities = state_dict["entities"]
    template = deepcopy(next(e for e in entities if e["source_entity_id"] == "probe-w10"))
    template["run_local_id"] = max(e["run_local_id"] for e in entities) + 1
    template["source_entity_id"] = "probe-w58"
    template["payload"].update({
        "event_id": "probe-w58",
        "event_name": "Synthetic import W58",
        "season_week": 58,
        "week": 58,
        "start_season_week": 58,
        "end_season_week": 58,
        "year_week": 58,
    })
    template["source_baseline_fingerprint"] = entity_content_fingerprint(
        entity_kind=template["entity_kind"],
        entity_schema_version=template["entity_schema_version"],
        scope=template["scope"],
        payload=template["payload"],
        references=(),
    )
    entities.append(template)
    component["fingerprint"] = RunPackageState.model_validate(state_dict).fingerprint
    reseal(row, payload)
    observed = saved_calendar(snapshot, SCOPE)
    assert observed["events"] == {"probe-w10": 10, "probe-w58": 58}
    assert observed["outside_target"] == ["probe-w58"]


@pytest.mark.parametrize("damage", ["missing-content", "missing-component", "empty-component",
                                   "missing-state", "bad-state-schema", "foreign-state"])
def test_rehashed_malformed_saved_component_cannot_be_read_as_no_violation(actual_saved_shape, damage):
    case, before, original, _ = actual_saved_shape
    snapshot = deepcopy(original)
    row = snapshot["saved_rows"][-1]
    payload = json.loads(row["payload_json"])
    if case == "full_unresolved":
        # The real rejected import leaves the initial Saved root untouched.
        # Exercise tampering on a detached forensic copy, not a fictional
        # successful import or a second write to the source database.
        assert original == before
        assert "run_package_state" not in payload["content"]
        state = RunPackageState(run_id=SCOPE[0], branch_id=SCOPE[1])
        payload["content"]["run_package_state"] = {
            "fingerprint": state.fingerprint, "state": state.model_dump(mode="json"),
        }
    else:
        assert case == "exclude_week58"
        assert "run_package_state" in payload["content"]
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
            component["fingerprint"] = RunPackageState.model_validate(component["state"]).fingerprint
    reseal(row, payload)
    with pytest.raises((ValueError, KeyError, TypeError)):
        saved_calendar(snapshot, SCOPE)
    if case == "full_unresolved":
        assert original == before  # the original Saved witness remains unmodified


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
    ("base_url", "http://127.0.0.1:12345/path"),
    ("base_url", "http://127.0.0.1:12345?query=value"),
    ("base_url", "http://127.0.0.1:12345#fragment"),
    ("base_url", "http://user@127.0.0.1:12345"),
    ("base_url", "http://127.0.0.1:012345"),
    ("base_url", "http://127.0.0.1:0"),
    ("base_url", "http://127.0.0.1:65536"),
    ("base_url", "http://127.0.0.1:12345/"),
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


@pytest.mark.parametrize("valid_schema", [True, False], ids=["read-success", "read-error"])
def test_signed_row_reader_closes_real_connection_on_success_and_error(tmp_path, monkeypatch, valid_schema):
    database = tmp_path / "reader.db"
    setup = sqlite3.connect(database)
    try:
        if valid_schema:
            setup.execute("CREATE TABLE branch_saved_revisions (" + ", ".join(ROW_FIELDS) + ")")
            setup.execute(
                "INSERT INTO branch_saved_revisions (revision_id, run_id, branch_id, sequence) "
                "VALUES (?, ?, ?, ?)", ("reader-revision", *SCOPE, 1),
            )
            setup.commit()
    finally:
        setup.close()

    connect = sqlite3.connect
    opened = []

    def tracked_connect(*args, **kwargs):
        connection = connect(*args, **kwargs)
        opened.append(connection)
        return connection

    monkeypatch.setattr("tools.release_calendar_import_diagnostic.sqlite3.connect", tracked_connect)
    try:
        if valid_schema:
            rows = read_signed_rows(database, SCOPE)
            assert len(rows) == 1 and rows[0]["revision_id"] == "reader-revision"
        else:
            with pytest.raises(sqlite3.OperationalError, match="no such table"):
                read_signed_rows(database, SCOPE)
        assert len(opened) == 1
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            opened[0].execute("SELECT 1")
    finally:
        for connection in opened:
            connection.close()


def _directory_bytes(root):
    return {path.name: path.read_bytes() for path in root.iterdir()}


def _write_wal_only_rows(writer):
    assert writer.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    writer.execute("PRAGMA wal_autocheckpoint=0")
    writer.execute("CREATE TABLE branch_saved_revisions (" + ", ".join(ROW_FIELDS) + ")")
    writer.execute(
        "INSERT INTO branch_saved_revisions (revision_id, run_id, branch_id, sequence) "
        "VALUES (?, ?, ?, ?)", ("wal-revision", *SCOPE, 1),
    )
    writer.commit()


@pytest.fixture
def actual_wal_source(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    writer = sqlite3.connect(live / "run.db")
    try:
        _write_wal_only_rows(writer)
        before = _directory_bytes(live)
        assert set(before) == {"run.db", "run.db-wal", "run.db-shm"}
        assert len(before["run.db-wal"]) > 32
        assert b"branch_saved_revisions" not in before["run.db"]
        yield live, before
    finally:
        writer.close()


def _copy_frozen_wal_bundle(source, root, include_shm):
    root.mkdir()
    for path in source.iterdir():
        if include_shm or path.name != "run.db-shm":
            shutil.copyfile(path, root / path.name)
    return {path.name: artifact(root, path) for path in root.iterdir()}


def _assert_repeated_reads_preserve_bundle(root, manifest, before):
    for _ in range(2):
        rows = read_evidence_signed_rows(root, manifest["run.db"], manifest, SCOPE)
        assert len(rows) == 1 and rows[0]["revision_id"] == "wal-revision"
        gc.collect()
        assert _directory_bytes(root) == before


def _assert_missing_companions_are_rejected(root, manifest):
    companions = set(manifest) & {"run.db-wal", "run.db-shm"}
    for name in sorted(companions):
        incomplete = dict(manifest)
        incomplete.pop(name)
        with pytest.raises(ValueError, match="Unmanifested SQLite companion"):
            read_evidence_signed_rows(root, manifest["run.db"], incomplete, SCOPE)


@pytest.mark.parametrize("include_shm", [True, False], ids=["with-shm", "without-shm"])
def test_sealed_wal_evidence_is_read_from_copy_without_changing_original_bytes(
    tmp_path, include_shm, actual_wal_source,
):
    live, live_before = actual_wal_source
    root = tmp_path / "bundle"
    manifest = _copy_frozen_wal_bundle(live, root, include_shm)
    before = _directory_bytes(root)
    _assert_repeated_reads_preserve_bundle(root, manifest, before)
    _assert_missing_companions_are_rejected(root, manifest)
    assert _directory_bytes(root) == before
    assert _directory_bytes(live) == live_before
