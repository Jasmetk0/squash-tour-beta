"""Closed history-copy proofs from one real manually supplied match.

The shared HTTP helper executes the engine once for this module and returns the
original v1 archive plus both ordinary-Branch history states. Every mutation
below is pure; none reruns the match or installs a candidate in a target DB.
"""
from __future__ import annotations

import pytest

from beta_engine.application.run_archive_supported_copy_service import build_supported_archive_copy
from beta_engine.domain import run_archive_copy_standalone_history_source as history_source
from beta_engine.domain import run_archive_copy_derivation as derivation_cache
from beta_engine.domain import run_archive_copy_origin as origin
from beta_engine.domain.run_archive_copy_identity import plan_archive_copy_identities
from beta_engine.domain.run_archive_copy_metadata_source import source_snapshot
from beta_engine.domain.run_archive_copy_metadata_transform import REVISION_FIELDS, saved_row
from beta_engine.domain.run_archive_copy_origin import validate_copy_origin_records
from beta_engine.domain.run_archive_copy_standalone import build_standalone_archive_copy
from beta_engine.domain.run_branch_archive import Archive, ArchiveError, decode, digest, encode, pack
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_ORIGIN_REFERENCE,
    ARCHIVE_COPY_SAVED_REVISION_KIND,
    ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND,
)
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.run_archive_standalone_history_copy import (
    HISTORY_ADAPTER, create_standalone_history_sources,
)

pytestmark = pytest.mark.pr_critical
CREATED_AT = "2026-12-11 12:00:00"


@pytest.fixture(scope="module")
def history_sources(tmp_path_factory):
    directory = tmp_path_factory.mktemp("standalone-history-proof")
    database = directory / "source.db"
    with pytest.MonkeyPatch.context() as environment:
        environment.delenv(ENVIRONMENT_VARIABLE, raising=False)
        with ApiServer(database_url=f"sqlite:///{database}") as server:
            sources = create_standalone_history_sources(server)
        server.app.state.runtime.repository._engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        database.with_name(database.name + suffix).unlink(missing_ok=True)
    assert not database.exists()
    return sources


def _build(raw):
    return build_supported_archive_copy(
        raw, command_id="standalone-history-proof",
        target_display_name="Complete standalone history copy", created_at=CREATED_AT,
    )


@pytest.fixture(scope="module")
def history_copy(history_sources):
    return _build(history_sources["archives"]["shared_viewer"])


def _viewer(data, branch_id):
    return next(row for row in data["revisions"]
                if row["kind"] == VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND
                and row["branch_id"] == branch_id)


def _branch(data, branch_id):
    return next(row for row in data["branches"] if row["branch_id"] == branch_id)


def _audit(data, revision_id):
    return next(row for row in data["audits"] if row["saved_revision_id"] == revision_id)


def _write_saved(row, payload, summary=None):
    if summary is None:
        summary = decode(row["change_summary_json"])
    values = {key: row[key] for key in REVISION_FIELDS}
    row.update(saved_row(values, payload, summary, row["created_at"]))


def _rehash_simulation(component):
    component["fingerprint"] = digest(encode({
        key: value for key, value in component.items() if key != "fingerprint"
    }))


def _unknown_viewer_summary(data, source):
    row = _viewer(data, source["saved_branch_id"])
    summary = decode(row["change_summary_json"])
    summary["future_revision_id"] = source["initial_revision_id"]
    _write_saved(row, decode(row["payload_json"]), summary)


def _no_op_viewer(data, source):
    row = _viewer(data, source["saved_branch_id"])
    payload, summary = decode(row["payload_json"]), decode(row["change_summary_json"])
    previous = summary["changes"][0]["previous_viewer_branch_id"]
    payload["run"]["viewer_branch_id"] = previous
    summary["changes"][0]["viewer_branch_id"] = previous
    _write_saved(row, payload, summary)
    audit = _audit(data, row["revision_id"])
    fields = decode(audit["payload_json"])
    fields["viewer_branch_id"] = previous
    audit["payload_json"] = encode(fields).decode()


def _nonempty_metadata_entry(data, source):
    row = _viewer(data, source["saved_branch_id"])
    payload = decode(row["payload_json"])
    slots = [{"run_id": source["run_id"], "future_id": "unmapped-entry"}]
    payload["content"]["run_entry_decision_slots"] = {
        "fingerprint": digest(encode(slots)), "slots": slots,
    }
    _write_saved(row, payload)


def _drop_sporting_viewer_content(data, source):
    row = _viewer(data, source["match_branch_id"])
    payload = decode(row["payload_json"])
    payload["content"] = {}
    _write_saved(row, payload)


def _coerced_viewer_sporting_scalar(data, source):
    row = _viewer(data, source["match_branch_id"])
    payload = decode(row["payload_json"])
    component = payload["content"]["simulation_slot_match_state"]
    group = component["groups"][0]
    group["week_ordinal"] = float(group["week_ordinal"])
    _rehash_simulation(component)
    _write_saved(row, payload)


def _changed_viewer_command_claim(data, source):
    row = _viewer(data, source["match_branch_id"])
    payload = decode(row["payload_json"])
    component = payload["content"]["simulation_slot_match_state"]
    command = component["commands"][0]
    command["request_fingerprint"] = digest(encode({"changed": command["request_fingerprint"]}))
    _rehash_simulation(component)
    _write_saved(row, payload)


def _shared_match_head(data, source):
    played = next(row for row in data["revisions"] if row["kind"] == "authoritative_simulation")
    branch = _branch(data, source["empty_branch_id"])
    branch["saved_head_revision_id"] = played["revision_id"]
    branch["forked_from_saved_revision_id"] = played["revision_id"]


def _shared_noninitial_empty_head(data, source):
    saved = _viewer(data, source["saved_branch_id"])
    branch = _branch(data, source["empty_branch_id"])
    branch["saved_head_revision_id"] = saved["revision_id"]
    branch["forked_from_branch_id"] = source["saved_branch_id"]
    branch["forked_from_saved_revision_id"] = saved["revision_id"]


def _foreign_previous_global_viewer(data, source):
    saved = _viewer(data, source["match_branch_id"])
    audit = _audit(data, saved["revision_id"])
    fields = decode(audit["payload_json"])
    fields["previous_viewer_branch_id"] = "unarchived-foreign-branch"
    audit["payload_json"] = encode(fields).decode()


def _wrong_audit_base(data, source):
    saved = _viewer(data, source["match_branch_id"])
    audit = _audit(data, saved["revision_id"])
    fields = decode(audit["payload_json"])
    fields["base_saved_revision_id"] = source["initial_revision_id"]
    audit["payload_json"] = encode(fields).decode()


@pytest.mark.parametrize("mutate", [
    pytest.param(_unknown_viewer_summary, id="unknown-viewer-reference"),
    pytest.param(_no_op_viewer, id="synthetic-no-op-viewer"),
    pytest.param(_nonempty_metadata_entry, id="nonempty-entry-on-empty-branch"),
    pytest.param(_drop_sporting_viewer_content, id="dropped-match-on-viewer-save"),
    pytest.param(_coerced_viewer_sporting_scalar, id="equal-python-value-different-json-type"),
    pytest.param(_changed_viewer_command_claim, id="changed-match-receipt-on-viewer-save"),
    pytest.param(_shared_match_head, id="shared-nonempty-match-head"),
    pytest.param(_shared_noninitial_empty_head, id="shared-noninitial-empty-head"),
    pytest.param(_foreign_previous_global_viewer, id="foreign-audit-global-viewer"),
    pytest.param(_wrong_audit_base, id="audit-base-outside-own-parent"),
])
def test_rehashed_history_rejects_unproven_viewer_changes_and_shared_authority(history_sources, mutate):
    data = source_snapshot(Archive(history_sources["archives"]["shared_viewer"]))
    mutate(data, history_sources)
    source = Archive(pack(**data))
    # The archive's ordinary envelope, DAG and Saved hashes are valid. The new
    # closed history profile must still reject the forged semantic transition.
    with pytest.raises(ArchiveError):
        history_source.validate_standalone_history_copy_source(source)


@pytest.mark.parametrize("variant", ["owned_viewer", "shared_viewer"])
def test_real_history_keeps_every_branch_and_its_original_global_viewer_audit(history_sources, variant):
    source = Archive(history_sources["archives"][variant])
    snapshot = source_snapshot(source)
    history_source.validate_standalone_history_copy_source(source)
    reconstructed = history_source.reconstruct_standalone_history_source(snapshot)
    assert encode(source_snapshot(reconstructed)) == encode(snapshot)
    assert len(source.branches) == 3
    if variant == "shared_viewer":
        saved = _viewer(snapshot, history_sources["match_branch_id"])
        summary = decode(saved["change_summary_json"])["changes"][0]
        audit = decode(_audit(snapshot, saved["revision_id"])["payload_json"])
        assert summary["previous_viewer_branch_id"] == history_sources["match_branch_id"]
        assert audit["previous_viewer_branch_id"] == history_sources["saved_branch_id"]
        assert summary["previous_viewer_branch_id"] != audit["previous_viewer_branch_id"]


def _unexpected_archive(*args, **kwargs):
    raise AssertionError("Nested source reached Archive before the preflight rejected it")


@pytest.mark.parametrize("marker", ["copy-schema", "legacy-schema-origin-reference"])
def test_nested_origin_is_rejected_before_recursive_archive_construction(history_sources, monkeypatch, marker):
    snapshot = source_snapshot(Archive(history_sources["archives"]["shared_viewer"]))
    row = _viewer(snapshot, history_sources["saved_branch_id"])
    if marker == "copy-schema":
        row["payload_schema_version"] = ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
    else:
        summary = decode(row["change_summary_json"])
        summary[ARCHIVE_COPY_ORIGIN_REFERENCE] = "nested-copy-origin"
        row["change_summary_json"] = encode(summary).decode()
    monkeypatch.setattr(history_source, "Archive", _unexpected_archive)
    with pytest.raises(ArchiveError) as error:
        history_source.reconstruct_standalone_history_source(snapshot)
    assert error.value.code == "invalid_copy_origin"


def _copied_snapshot(history_copy):
    return source_snapshot(Archive(history_copy.candidate.raw))


def _mapped_viewer(data, history_copy, original_branch_id):
    return _viewer(data, history_copy.plan.target_id("branch", original_branch_id))


def test_sealed_history_cannot_trim_a_sibling_outside_the_selected_match_lineage(history_sources, history_copy):
    data = _copied_snapshot(history_copy)
    branch_id = history_copy.plan.target_id("branch", history_sources["saved_branch_id"])
    saved = _viewer(data, branch_id)
    data["revisions"] = [row for row in data["revisions"] if row["revision_id"] != saved["revision_id"]]
    data["audits"] = [row for row in data["audits"] if row["saved_revision_id"] != saved["revision_id"]]
    _branch(data, branch_id)["saved_head_revision_id"] = history_copy.plan.target_id(
        "revision", history_sources["initial_revision_id"],
    )
    with pytest.raises(ArchiveError, match="requires missing record"):
        Archive(pack(**data))


def test_rehashing_a_copied_viewer_cannot_remove_the_original_match(history_sources, history_copy):
    data = _copied_snapshot(history_copy)
    row = _mapped_viewer(data, history_copy, history_sources["match_branch_id"])
    payload = decode(row["payload_json"])
    payload["content"] = {}
    _write_saved(row, payload)
    with pytest.raises(ArchiveError, match="copied record differs"):
        Archive(pack(**data))


def _alter_copied_viewer_time(data, row):
    row["created_at"] = "2026-12-12 00:00:00"


def _alter_copied_viewer_audit(data, row):
    audit = _audit(data, row["revision_id"])
    fields = decode(audit["payload_json"])
    fields["previous_viewer_branch_id"] = decode(row["payload_json"])["run"]["viewer_branch_id"]
    audit["payload_json"] = encode(fields).decode()


@pytest.mark.parametrize("mutate", [_alter_copied_viewer_time, _alter_copied_viewer_audit])
def test_sealed_viewer_time_and_global_audit_are_protected_outside_the_saved_hash(
    history_sources, history_copy, mutate,
):
    data = _copied_snapshot(history_copy)
    row = _mapped_viewer(data, history_copy, history_sources["match_branch_id"])
    mutate(data, row)
    with pytest.raises(ArchiveError, match="copied record differs"):
        Archive(pack(**data))


def test_complete_candidate_retains_all_history_and_exact_v1_receipt_composition(history_sources, history_copy):
    assert history_copy.adapter_version == HISTORY_ADAPTER
    copied = Archive(history_copy.candidate.raw)
    validate_copy_origin_records(revisions=copied.revisions, audits=copied.audits)
    assert len(copied.branches) == 3
    assert len(copied.revisions) == 5
    assert len(copied.audits) == 4
    played = next(row for row in copied.revisions if row.kind == "authoritative_simulation")
    component = decode(played.payload_json)["content"]["simulation_slot_match_state"]
    receipt = decode(component["commands"][0]["result_json"])
    assert receipt["adapter_version"] == "standalone_match_archive_copy.v1"
    assert receipt["retryable"] is False
    assert history_sources["archives"]["shared_viewer"] == history_copy.plan.source_raw


def test_published_standalone_v1_candidate_remains_byte_exact_through_new_dispatch(history_sources):
    raw = history_sources["standalone_v1_archive"]
    selected = _build(raw)
    plan = plan_archive_copy_identities(
        raw, command_id=selected.plan.command_id,
        target_display_name=selected.plan.target_display_name,
    )
    original = build_standalone_archive_copy(plan, created_at=CREATED_AT)
    assert selected.adapter_version == "standalone_match_archive_copy.v1"
    assert selected.candidate.raw == original.raw


def _count_derivations(monkeypatch):
    calls = []
    derive = origin._derive_expected_copy

    def counted(boundary):
        calls.append(origin.field_value(boundary, "revision_id"))
        return derive(boundary)

    monkeypatch.setattr(origin, "_derive_expected_copy", counted)
    return calls


def _verify_with_derivations(data, derivations):
    validate_copy_origin_records(
        revisions=data["revisions"], audits=data["audits"], derivations=derivations,
    )


def _remove_actual_sibling(data, row):
    data["revisions"] = [item for item in data["revisions"]
                         if item["revision_id"] != row["revision_id"]]
    data["audits"] = [item for item in data["audits"]
                      if item["saved_revision_id"] != row["revision_id"]]


@pytest.mark.parametrize("mutate", [
    _alter_copied_viewer_time, _alter_copied_viewer_audit, _remove_actual_sibling,
])
def test_reusing_only_expected_records_still_rejects_each_changed_actual_group(
    history_sources, history_copy, monkeypatch, mutate,
):
    data = _copied_snapshot(history_copy)
    calls = _count_derivations(monkeypatch)
    derivations = derivation_cache.CopyOriginDerivations()
    _verify_with_derivations(data, derivations)
    _verify_with_derivations(data, derivations)
    assert len(calls) == 1
    sibling = _mapped_viewer(data, history_copy, history_sources["saved_branch_id"])
    mutate(data, sibling)
    with pytest.raises(ArchiveError, match="copied record differs|requires missing record"):
        _verify_with_derivations(data, derivations)
    # A hit reuses the expected derivation; current records are still compared.
    assert len(calls) == 1


def _boundary_record(data):
    return next(row for row in data["revisions"]
                if row["kind"] == ARCHIVE_COPY_SAVED_REVISION_KIND)


def test_derivation_key_covers_boundary_time_outside_the_saved_hash(history_copy, monkeypatch):
    data = _copied_snapshot(history_copy)
    calls = _count_derivations(monkeypatch)
    derivations = derivation_cache.CopyOriginDerivations()
    _verify_with_derivations(data, derivations)
    boundary = _boundary_record(data)
    original_hash = boundary["content_hash"]
    boundary["created_at"] = "2099-12-31 23:59:58"
    assert boundary["content_hash"] == original_hash
    with pytest.raises(ArchiveError, match="copy boundary differs"):
        _verify_with_derivations(data, derivations)
    assert len(calls) == 2


def test_a_caller_cannot_mutate_the_next_expected_record_set(history_copy, monkeypatch):
    data = _copied_snapshot(history_copy)
    calls = _count_derivations(monkeypatch)
    derivations = derivation_cache.CopyOriginDerivations()
    _verify_with_derivations(data, derivations)
    signature = digest(encode(origin.revision_record(_boundary_record(data))))
    returned = derivations.get(signature)
    returned["revisions"].clear()
    returned["audits"].clear()
    _verify_with_derivations(data, derivations)
    assert len(calls) == 1


def test_oversized_derivation_is_validated_without_retaining_it(history_copy, monkeypatch):
    data = _copied_snapshot(history_copy)
    calls = _count_derivations(monkeypatch)
    monkeypatch.setattr(derivation_cache, "MAX_DERIVATION_BYTES", 1)
    derivations = derivation_cache.CopyOriginDerivations()
    _verify_with_derivations(data, derivations)
    _verify_with_derivations(data, derivations)
    signature = digest(encode(origin.revision_record(_boundary_record(data))))
    assert derivations.get(signature) is None
    assert len(calls) == 2


def test_new_operation_has_its_own_expected_derivation(history_copy, monkeypatch):
    data = _copied_snapshot(history_copy)
    calls = _count_derivations(monkeypatch)
    first = derivation_cache.CopyOriginDerivations()
    second = derivation_cache.CopyOriginDerivations()
    _verify_with_derivations(data, first)
    _verify_with_derivations(data, first)
    _verify_with_derivations(data, second)
    assert len(calls) == 2
