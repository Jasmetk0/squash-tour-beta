"""Metadata-only copies preserve history and carry a verifiable source witness."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
from types import SimpleNamespace

import pytest

from beta_engine.domain import run_branch_archive
from beta_engine.domain.run_archive_copy_identity import plan_archive_copy_identities
from beta_engine.domain.run_archive_copy_metadata import build_metadata_only_archive_copy
from beta_engine.domain import run_archive_copy_metadata_source as metadata_source
from beta_engine.domain.run_archive_copy_metadata_source import source_snapshot
from beta_engine.domain.run_archive_copy_origin import (
    copy_origin_revision_id,
    validate_copy_boundary_audit,
    validate_copy_origin_records,
)
from beta_engine.domain.run_branch_archive import Archive, ArchiveError, decode, digest, encode, pack
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_ORIGIN_REFERENCE,
    ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    saved_revision_content_hash,
    viewer_branch_saved_revision_change_summary,
    viewer_branch_saved_revision_payload,
)
from tests.domain.test_run_archive_copy_identity import (
    restored_history as restored_history,
    saved_history as saved_history,
)
from tests.domain.test_run_branch_archive import minimal as minimal

pytestmark = pytest.mark.pr_critical
CREATED_AT = "2026-12-11 12:00:00"


def _plan(data, *, raw=None, name="Independent copy", command="copy-request"):
    return plan_archive_copy_identities(
        pack(**data) if raw is None else raw,
        command_id=command, target_display_name=name,
    )


def _candidate(data, **options):
    plan = _plan(data, **options)
    return plan, build_metadata_only_archive_copy(plan, created_at=CREATED_AT)


def _row(data, revision_id):
    return next(row for row in data["revisions"] if row["revision_id"] == revision_id)


def _rehash(row):
    values = {key: row[key] for key in (
        "revision_id", "run_id", "branch_id", "sequence", "parent_revision_id",
        "kind", "payload_schema_version",
    )}
    row["content_hash"] = saved_revision_content_hash(
        **values, payload=decode(row["payload_json"]),
        change_summary=decode(row["change_summary_json"]),
    )


def _new_revision(values, payload, summary, created_at):
    row = {
        **values, "content_hash_algorithm": "sha256", "content_hash": "",
        "payload_json": encode(payload).decode(),
        "change_summary_json": encode(summary).decode(), "created_at": created_at,
    }
    _rehash(row)
    return row


def _sort(data):
    data["branches"].sort(key=lambda row: row["branch_id"])
    data["revisions"].sort(key=lambda row: (row["sequence"], row["revision_id"]))
    data["audits"].sort(key=lambda row: row["audit_event_id"])
    return data


def _origin(data, candidate):
    boundary = _row(data, candidate.boundary_revision_id)
    return decode(boundary["change_summary_json"])["origin_manifest"]


@pytest.fixture
def shared_history(saved_history):
    data = deepcopy(saved_history)
    data["branches"].append({
        "branch_id": "shared", "display_name": "Shared Viewer", "status": "active",
        "branch_seed": 12, "forked_from_branch_id": "fork",
        "forked_from_saved_revision_id": "viewer-save",
        "saved_head_revision_id": "viewer-save", "metadata_json": "{}", "role": "included",
    })
    payload = viewer_branch_saved_revision_payload(
        base_payload=decode(data["revisions"][0]["payload_json"]),
        run_id="run", display_name="Current source name", run_status="working",
        timeline_start_season=2000, timeline_end_season=2049,
        branch_id="branch", branch_display_name="Timeline 1", branch_status="active",
        forked_from_branch_id=None, forked_from_saved_revision_id=None,
        viewer_branch_id="shared",
    )
    data["revisions"].append(_new_revision(
        {
            "revision_id": "activate-shared", "run_id": "run", "branch_id": "branch",
            "sequence": 2, "parent_revision_id": "root",
            "kind": "viewer_branch_selection", "payload_schema_version": "run_saved_revision_v1",
        },
        payload,
        viewer_branch_saved_revision_change_summary(
            previous_viewer_branch_id="branch", viewer_branch_id="shared",
        ),
        "2026-11-02 00:00:00",
    ))
    data["audits"].append({
        "audit_event_id": "audit-activate", "run_id": "run", "branch_id": "branch",
        "saved_revision_id": "activate-shared", "event_kind": "saved_revision_created",
        "payload_json": encode({
            "base_saved_revision_id": "root", "draft_id": "other-draft",
            "saved_draft_version": 2, "previous_viewer_branch_id": "fork",
            "viewer_branch_id": "shared",
        }).decode(),
        "created_at": "2026-11-02 00:00:01",
    })
    data["branches"][0]["saved_head_revision_id"] = "activate-shared"
    data["run"].update(
        display_name="Current source name", viewer_branch_id="shared",
        activation_revision_id="activate-shared",
    )
    data["selected_head_revision_id"] = "activate-shared"
    return _sort(data)


def test_copy_preserves_shared_history_and_adds_one_current_name_boundary(shared_history):
    before = pack(**shared_history)
    plan, candidate = _candidate(shared_history)
    copied = Archive(candidate.raw)
    rows = {row.revision_id: row for row in copied.revisions}
    source = Archive(before)
    assert plan.source_raw == before == pack(**shared_history)
    assert candidate.archive_digest == digest(candidate.raw)
    assert len(rows) == len(source.revisions) + 1
    assert len(copied.audits) == len(source.audits) + 1
    assert copied.run.run_id == plan.target_run_id != source.run.run_id
    assert copied.run.display_name == "Independent copy"
    assert copied.run.activation_revision_id == candidate.boundary_revision_id
    assert copied.run.viewer_branch_id == plan.target_id("branch", "shared")

    boundary = rows[candidate.boundary_revision_id]
    payload = decode(boundary.payload_json)
    assert boundary.branch_id == plan.target_id("branch", "shared")
    assert boundary.parent_revision_id == plan.target_id("revision", "viewer-save")
    assert boundary.sequence == 3 and boundary.created_at == CREATED_AT
    assert payload["run"]["display_name"] == "Independent copy"
    assert payload["run"]["viewer_branch_id"] == boundary.branch_id
    assert payload["branch"]["display_name"] == "Shared Viewer"
    assert payload["branch"]["forked_from_branch_id"] == plan.target_id("branch", "fork")
    assert payload["branch"]["forked_from_saved_revision_id"] == boundary.parent_revision_id
    assert payload["content"] == {}

    for original in source.revisions:
        derived = rows[plan.target_id("revision", original.revision_id)]
        assert derived.created_at == original.created_at
        assert derived.kind == original.kind
        assert derived.sequence == original.sequence
        assert derived.content_hash != original.content_hash
        assert derived.payload_schema_version == ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
        assert copy_origin_revision_id(derived) == boundary.revision_id
        assert decode(derived.payload_json)["run"]["display_name"] == decode(original.payload_json)["run"]["display_name"]
        assert decode(derived.change_summary_json).get("summary") == decode(original.change_summary_json).get("summary")
    assert len([row for row in copied.revisions if row.sequence == 1]) == 1
    allocated = {entry.source_id for entry in plan.identities} | {
        entry.target_id for entry in plan.identities
    }
    assert candidate.boundary_revision_id not in allocated
    assert candidate.boundary_audit_id not in allocated


def _empty_entry_components():
    return {
        key: {"fingerprint": digest(encode([])), field: []}
        for key, field in (
            ("run_entry_decision_slots", "slots"),
            ("application_validation_slots", "slots"),
            ("tournament_application_submissions", "submissions"),
            ("definitive_wild_card_assignments", "assignments"),
            ("player_tour_entry_triggers", "triggers"),
        )
    }


def _set_content(data, revision_id, content):
    row = _row(data, revision_id)
    payload = decode(row["payload_json"])
    payload["content"] = content
    row["payload_json"] = encode(payload).decode()
    _rehash(row)


def test_production_empty_entry_snapshots_remain_explicit_and_follow_the_viewer_head(saved_history):
    data = deepcopy(saved_history)
    empty_entries = _empty_entry_components()
    _set_content(data, "viewer-save", empty_entries)
    original = pack(**data)
    plan, candidate = _candidate(data)
    copied = source_snapshot(Archive(candidate.raw))
    historical = _row(copied, plan.target_id("revision", "viewer-save"))
    boundary = _row(copied, candidate.boundary_revision_id)
    root = _row(copied, plan.target_id("revision", "root"))
    assert decode(historical["payload_json"])["content"] == empty_entries
    assert decode(boundary["payload_json"])["content"] == empty_entries
    assert decode(root["payload_json"])["content"] == {}
    assert decode(historical["payload_json"])["branch"]["branch_id"] != "fork"
    assert historical["content_hash"] != _row(data, "viewer-save")["content_hash"]
    assert plan.source_raw == original == pack(**data)
    assert pack(**_origin(copied, candidate)["source"]) == original


def test_boundary_does_not_borrow_explicit_empty_projections_from_activation_owner(shared_history):
    data = deepcopy(shared_history)
    empty_entries = _empty_entry_components()
    _set_content(data, "activate-shared", empty_entries)
    plan, candidate = _candidate(data)
    copied = source_snapshot(Archive(candidate.raw))
    boundary = _row(copied, candidate.boundary_revision_id)
    historical_activation = _row(copied, plan.target_id("revision", "activate-shared"))
    assert decode(historical_activation["payload_json"])["content"] == empty_entries
    assert decode(boundary["payload_json"])["content"] == {}
    assert boundary["parent_revision_id"] == plan.target_id("revision", "viewer-save")


@pytest.mark.parametrize("component", [
    "run_entry_decision_slots", "application_validation_slots",
    "tournament_application_submissions", "definitive_wild_card_assignments",
    "player_tour_entry_triggers",
])
@pytest.mark.parametrize("corruption", ["nonempty", "fingerprint", "extra_owner"])
def test_empty_entry_support_does_not_admit_items_bad_hashes_or_untyped_owners(
    saved_history, component, corruption,
):
    data = deepcopy(saved_history)
    entry = _empty_entry_components()[component]
    collection = next(key for key in entry if key != "fingerprint")
    if corruption == "nonempty":
        entry[collection].append({"run_id": "run", "branch_id": "fork"})
        entry["fingerprint"] = digest(encode(entry[collection]))
    elif corruption == "fingerprint":
        entry["fingerprint"] = "0" * 64
    else:
        entry["run_id"] = "run"
    _set_content(data, "viewer-save", {component: entry})
    with pytest.raises(ArchiveError, match="exact authenticated empty Entry"):
        build_metadata_only_archive_copy(_plan(data), created_at=CREATED_AT)


def test_shared_nonempty_head_requires_existing_production_materialization(shared_history):
    data = deepcopy(shared_history)
    _set_content(data, "viewer-save", _empty_entry_components())
    with pytest.raises(ArchiveError, match="shared nonempty HEAD"):
        build_metadata_only_archive_copy(_plan(data), created_at=CREATED_AT)


def test_audit_previous_current_viewer_is_not_regenerated_from_parent(shared_history):
    plan, candidate = _candidate(shared_history)
    copied = Archive(candidate.raw)
    revision = next(row for row in copied.revisions
                    if row.revision_id == plan.target_id("revision", "activate-shared"))
    audit = next(row for row in copied.audits
                 if row.audit_event_id == plan.target_id("audit", "audit-activate"))
    change = decode(revision.change_summary_json)["changes"][0]
    value = decode(audit.payload_json)
    assert change["previous_viewer_branch_id"] == plan.target_id("branch", "branch")
    assert value["previous_viewer_branch_id"] == plan.target_id("branch", "fork")
    assert value["draft_id"] == plan.target_id("draft", "other-draft")
    assert value["saved_draft_version"] == 2
    assert audit.created_at == "2026-11-02 00:00:01"
    assert revision.created_at == "2026-11-02 00:00:00"


def test_canonical_source_is_reconstructable_while_raw_digest_and_size_are_claims(saved_history):
    raw = pack(**saved_history)
    reformatted = json.dumps(decode(raw), indent=2).encode()
    first_plan, first = _candidate(saved_history)
    second_plan, second = _candidate(saved_history, raw=reformatted)
    first_origin = _origin(source_snapshot(Archive(first.raw)), first)
    second_origin = _origin(source_snapshot(Archive(second.raw)), second)
    assert first_origin["source"] == second_origin["source"]
    assert first.source_canonical_digest == second.source_canonical_digest
    reconstructed = pack(**first_origin["source"])
    assert digest(reconstructed) == first.source_canonical_digest
    assert source_snapshot(Archive(reconstructed)) == source_snapshot(Archive(raw))
    assert first_origin["input_claim"]["archive_digest"] == digest(raw)
    assert second_origin["input_claim"]["archive_digest"] == digest(reformatted)
    assert first_origin["input_claim"]["archive_size_bytes"] == len(raw)
    assert second_origin["input_claim"]["archive_size_bytes"] == len(reformatted)
    assert first_plan.identities != second_plan.identities
    assert "source_raw" not in first_origin


def test_candidate_is_immutable_and_deterministic_for_exact_plan_and_timestamp(saved_history):
    plan, first = _candidate(saved_history)
    assert first == build_metadata_only_archive_copy(plan, created_at=CREATED_AT)
    with pytest.raises(FrozenInstanceError):
        first.raw = b"changed"
    later = build_metadata_only_archive_copy(plan, created_at="2026-12-11 12:00:01")
    assert later.archive_digest != first.archive_digest
    assert later.boundary_revision_id == first.boundary_revision_id
    with pytest.raises(ArchiveError, match="actual source bytes"):
        build_metadata_only_archive_copy(replace(plan, archive_digest="0" * 64), created_at=CREATED_AT)


@pytest.mark.parametrize("created_at", [None, "", "yesterday", "2026-99-11 12:00:00"])
def test_boundary_requires_an_explicit_valid_timestamp(saved_history, created_at):
    with pytest.raises(ArchiveError):
        build_metadata_only_archive_copy(_plan(saved_history), created_at=created_at)


@pytest.mark.parametrize("field", ["created_at", "payload_json", "change_summary_json"])
def test_rehashed_historical_row_cannot_diverge_from_sealed_source(saved_history, field):
    plan, candidate = _candidate(saved_history)
    data = source_snapshot(Archive(candidate.raw))
    row = _row(data, plan.target_id("revision", "root"))
    if field == "created_at":
        row[field] = "2020-01-01 00:00:00"  # Not part of the ordinary Saved hash.
    elif field == "payload_json":
        payload = decode(row[field])
        payload["run"]["display_name"] = "Rewritten past"
        row[field] = encode(payload).decode()
    else:
        summary = decode(row[field])
        summary["summary"] = "Invented historical event"
        row[field] = encode(summary).decode()
    _rehash(row)
    with pytest.raises(ArchiveError, match="copied record differs"):
        Archive(pack(**data))


@pytest.mark.parametrize("field", ["created_at", "previous_viewer_branch_id"])
def test_historical_audit_is_sealed_even_though_it_has_no_saved_hash(shared_history, field):
    plan, candidate = _candidate(shared_history)
    data = source_snapshot(Archive(candidate.raw))
    audit = next(row for row in data["audits"]
                 if row["audit_event_id"] == plan.target_id("audit", "audit-activate"))
    if field == "created_at":
        audit[field] = "2020-01-01 00:00:00"
    else:
        payload = decode(audit["payload_json"])
        payload[field] = plan.target_id("branch", "branch")
        audit["payload_json"] = encode(payload).decode()
    with pytest.raises(ArchiveError, match="copied record differs"):
        Archive(pack(**data))


@pytest.mark.parametrize("target", ["historical_payload", "historical_audit", "boundary"])
def test_live_group_proof_distinguishes_numeric_json_types_without_relying_on_requested_hash(saved_history, target):
    plan, candidate = _candidate(saved_history)
    data = source_snapshot(Archive(candidate.raw))
    if target == "historical_payload":
        row = _row(data, plan.target_id("revision", "root"))
        payload = decode(row["payload_json"])
        payload["run"]["timeline_start_season"] = 2000.0
        row["payload_json"] = encode(payload).decode()
    elif target == "historical_audit":
        audit = next(row for row in data["audits"]
                     if row["audit_event_id"] == plan.target_id("audit", "audit-save"))
        payload = decode(audit["payload_json"])
        payload["saved_draft_version"] = True  # Python considers True == 1.
        audit["payload_json"] = encode(payload).decode()
    else:
        boundary = _row(data, candidate.boundary_revision_id)
        boundary["sequence"] = float(boundary["sequence"])
    # The complete proof must reject even an unrequested sibling with its old
    # declared hash; normal requested-row verification is not a substitute.
    with pytest.raises(ArchiveError):
        validate_copy_origin_records(revisions=data["revisions"], audits=data["audits"])


def test_boundary_time_and_separately_loaded_audit_are_bound_to_the_manifest(saved_history):
    _, candidate = _candidate(saved_history)
    data = source_snapshot(Archive(candidate.raw))
    boundary = _row(data, candidate.boundary_revision_id)
    audit = next(row for row in data["audits"] if row["audit_event_id"] == candidate.boundary_audit_id)
    decoded_boundary = {key: value for key, value in boundary.items()
                        if key not in {"payload_json", "change_summary_json"}}
    decoded_boundary.update(payload=decode(boundary["payload_json"]),
                            change_summary=decode(boundary["change_summary_json"]))
    decoded_audit = {key: value for key, value in audit.items() if key != "payload_json"}
    decoded_audit["payload"] = decode(audit["payload_json"])
    validate_copy_boundary_audit(SimpleNamespace(**decoded_boundary), SimpleNamespace(**decoded_audit))
    decoded_audit["created_at"] = "2020-01-01 00:00:00"
    with pytest.raises(ArchiveError, match="activity audit differs"):
        validate_copy_boundary_audit(SimpleNamespace(**decoded_boundary), SimpleNamespace(**decoded_audit))
    boundary["created_at"] = "2020-01-01 00:00:00"
    with pytest.raises(ArchiveError, match="boundary differs"):
        Archive(pack(**data))


def _mutate_original_record(manifest, field, value):
    manifest["source"]["revisions"][0][field] = value
    manifest["source_canonical_digest"] = digest(pack(**manifest["source"]))


@pytest.mark.parametrize("mutate", [
    pytest.param(lambda m: m["identities"][0].update(target_id="unrelated-target"), id="map"),
    pytest.param(lambda m: m["input_claim"].update(
        archive_size_bytes=m["input_claim"]["archive_size_bytes"] + 1,
    ), id="raw-claim"),
    pytest.param(lambda m: m.update(source_canonical_digest="0" * 64), id="canonical-digest"),
    pytest.param(lambda m: _mutate_original_record(m, "content_hash", "0" * 64), id="source-hash"),
    pytest.param(lambda m: _mutate_original_record(m, "created_at", "2020-01-01 00:00:00"), id="source-time"),
    pytest.param(lambda m: m.update(target_display_name="Forged current name"), id="target-name"),
    pytest.param(lambda m: m.update(schema_version="future.v99"), id="proof-version"),
    pytest.param(lambda m: m.update(ignored_reference="foreign"), id="unknown-field"),
])
def test_rehashing_boundary_does_not_repair_an_inconsistent_origin(saved_history, mutate):
    _, candidate = _candidate(saved_history)
    data = source_snapshot(Archive(candidate.raw))
    boundary = _row(data, candidate.boundary_revision_id)
    summary = decode(boundary["change_summary_json"])
    mutate(summary["origin_manifest"])
    boundary["change_summary_json"] = encode(summary).decode()
    _rehash(boundary)
    with pytest.raises((ArchiveError, ValueError)):
        Archive(pack(**data))


def test_downgrading_a_copied_row_does_not_detach_its_origin(saved_history):
    plan, candidate = _candidate(saved_history)
    data = source_snapshot(Archive(candidate.raw))
    root = _row(data, plan.target_id("revision", "root"))
    root["payload_schema_version"] = "empty_run_saved_revision_v1"
    summary = decode(root["change_summary_json"])
    del summary[ARCHIVE_COPY_ORIGIN_REFERENCE]
    root["change_summary_json"] = encode(summary).decode()
    _rehash(root)
    with pytest.raises(ArchiveError, match="copied record differs"):
        Archive(pack(**data))


def test_incomplete_group_is_rejected_even_when_missing_sibling_is_not_on_viewer_lineage(shared_history):
    plan, candidate = _candidate(shared_history)
    data = source_snapshot(Archive(candidate.raw))
    missing_id = plan.target_id("revision", "activate-shared")
    data["revisions"] = [row for row in data["revisions"] if row["revision_id"] != missing_id]
    data["audits"] = [row for row in data["audits"] if row["saved_revision_id"] != missing_id]
    branch = next(row for row in data["branches"] if row["branch_id"] == plan.target_id("branch", "branch"))
    branch["saved_head_revision_id"] = plan.target_id("revision", "root")
    data["selected_head_revision_id"] = branch["saved_head_revision_id"]
    with pytest.raises(ArchiveError, match="requires missing record"):
        Archive(pack(**data))


def test_partial_export_without_copy_witness_fails_closed(minimal):
    data = deepcopy(minimal)
    data["full_run"] = True
    plan, candidate = _candidate(data)
    partial = source_snapshot(Archive(candidate.raw))
    root_id = plan.target_id("revision", "root")
    partial["revisions"] = [_row(partial, root_id)]
    partial["audits"] = []
    partial["branches"][0]["saved_head_revision_id"] = root_id
    partial["run"].update(display_name="Archive", activation_revision_id=root_id)
    partial.update(full_run=False, selected_head_revision_id=root_id)
    with pytest.raises(ArchiveError, match="missing its origin witness"):
        Archive(pack(**partial))


def test_old_archive_schema_allowlist_rejects_all_copied_history(saved_history, monkeypatch):
    _, candidate = _candidate(saved_history)
    monkeypatch.setattr(run_branch_archive, "SUPPORTED_SCHEMAS", {
        schema for schema in run_branch_archive.SUPPORTED_SCHEMAS
        if schema != ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
    })
    with pytest.raises(ArchiveError) as error:
        Archive(candidate.raw)
    assert error.value.code == "unsupported_saved_schema"


@pytest.mark.parametrize("unsupported", ["component", "branch_metadata", "summary", "kind"])
def test_unknown_source_content_or_references_fail_closed(saved_history, unsupported):
    data = deepcopy(saved_history)
    row = data["revisions"][-1]
    if unsupported == "component":
        payload = decode(row["payload_json"])
        payload["content"]["initial_world"] = {}
        row["payload_json"] = encode(payload).decode()
    elif unsupported == "branch_metadata":
        data["branches"][0]["metadata_json"] = '{"unmapped_revision_id":"root"}'
    elif unsupported == "summary":
        summary = decode(row["change_summary_json"])
        summary["future_reference"] = "root"
        row["change_summary_json"] = encode(summary).decode()
    else:
        row["kind"] = "future_metadata_kind"
    _rehash(row)
    with pytest.raises(ArchiveError) as error:
        build_metadata_only_archive_copy(_plan(data), created_at=CREATED_AT)
    assert error.value.code == "unsupported_metadata_copy_source"


@pytest.mark.parametrize("section,field,value", [
    ("run", "display_name", {"run_id": "unmapped-source"}),
    ("run", "status", {"revision_id": "unmapped-source"}),
    ("run", "timeline_start_season", True),
    ("branch", "display_name", ["unmapped-source"]),
])
def test_older_metadata_scalars_cannot_hide_opaque_references(shared_history, section, field, value):
    data = deepcopy(shared_history)
    row = data["revisions"][0]
    payload = decode(row["payload_json"])
    payload[section][field] = value
    row["payload_json"] = encode(payload).decode()
    _rehash(row)
    with pytest.raises(ArchiveError) as error:
        build_metadata_only_archive_copy(_plan(data), created_at=CREATED_AT)
    assert error.value.code == "unsupported_metadata_copy_source"


def test_restore_and_copy_of_copy_are_explicitly_outside_this_adapter(restored_history, saved_history):
    with pytest.raises(ArchiveError, match="restore checkpoints"):
        build_metadata_only_archive_copy(_plan(restored_history), created_at=CREATED_AT)
    _, candidate = _candidate(saved_history)
    with pytest.raises(ArchiveError, match="reference schema"):
        plan_archive_copy_identities(candidate.raw, command_id="copy-again", target_display_name="Third Run")


def test_rehashed_outer_boundary_rejects_an_embedded_copy_source(saved_history):
    _, candidate = _candidate(saved_history)
    data = source_snapshot(Archive(candidate.raw))
    nested = deepcopy(data)
    boundary = _row(data, candidate.boundary_revision_id)
    summary = decode(boundary["change_summary_json"])
    summary["origin_manifest"]["source"] = nested
    summary["origin_manifest"]["source_canonical_digest"] = digest(pack(**nested))
    boundary["change_summary_json"] = encode(summary).decode()
    _rehash(boundary)
    with pytest.raises(ArchiveError, match="Nested or unsupported copy source"):
        Archive(pack(**data))


def test_nested_copy_source_is_rejected_before_recursive_archive_construction(saved_history, monkeypatch):
    _, candidate = _candidate(saved_history)
    snapshot = source_snapshot(Archive(candidate.raw))
    reads = []

    def forbidden_archive_read(raw):
        reads.append(raw)
        raise AssertionError("Nested source entered Archive before the preflight")

    monkeypatch.setattr(metadata_source, "Archive", forbidden_archive_read)
    with pytest.raises(ArchiveError, match="Nested or unsupported copy source"):
        metadata_source.reconstruct_source(snapshot)
    assert reads == []


@pytest.mark.parametrize("field", [ARCHIVE_COPY_ORIGIN_REFERENCE, "origin_manifest"])
def test_source_provenance_markers_are_rejected_even_with_an_old_schema(saved_history, field, monkeypatch):
    snapshot = deepcopy(saved_history)
    row = snapshot["revisions"][0]
    summary = decode(row["change_summary_json"])
    summary[field] = "copy-witness"
    row["change_summary_json"] = encode(summary).decode()

    def forbidden_archive_read(raw):
        raise AssertionError("Source provenance was interpreted before preflight rejection")

    monkeypatch.setattr(metadata_source, "Archive", forbidden_archive_read)
    with pytest.raises(ArchiveError, match="Nested copy origin"):
        metadata_source.reconstruct_source(snapshot)


def test_later_ordinary_save_preserves_the_origin_without_fixing_current_heads(shared_history):
    plan, candidate = _candidate(shared_history)
    data = source_snapshot(Archive(candidate.raw))
    boundary = _row(data, candidate.boundary_revision_id)
    branch = next(row for row in data["branches"] if row["branch_id"] == boundary["branch_id"])
    target_viewer = plan.target_id("branch", "branch")
    payload = decode(boundary["payload_json"])
    payload["run"]["viewer_branch_id"] = target_viewer
    later = _new_revision(
        {
            "revision_id": "ordinary-after-copy", "run_id": plan.target_run_id,
            "branch_id": branch["branch_id"], "sequence": boundary["sequence"] + 1,
            "parent_revision_id": boundary["revision_id"], "kind": "viewer_branch_selection",
            "payload_schema_version": "run_saved_revision_v1",
        }, payload,
        viewer_branch_saved_revision_change_summary(
            previous_viewer_branch_id=branch["branch_id"], viewer_branch_id=target_viewer,
        ),
        "2026-12-12 00:00:00",
    )
    data["revisions"].append(later)
    data["audits"].append({
        "audit_event_id": "ordinary-audit-after-copy", "run_id": plan.target_run_id,
        "branch_id": branch["branch_id"], "saved_revision_id": later["revision_id"],
        "event_kind": "saved_revision_created",
        "payload_json": encode({
            "base_saved_revision_id": boundary["revision_id"], "draft_id": "new-draft",
            "saved_draft_version": 1, "previous_viewer_branch_id": branch["branch_id"],
            "viewer_branch_id": target_viewer,
        }).decode(),
        "created_at": "2026-12-12 00:00:00",
    })
    branch["saved_head_revision_id"] = later["revision_id"]
    data["run"].update(viewer_branch_id=target_viewer, activation_revision_id=later["revision_id"])
    reopened = Archive(pack(**_sort(data)))
    assert reopened.run.viewer_branch_id == target_viewer
    assert copy_origin_revision_id(later) is None
    validate_copy_origin_records(revisions=reopened.revisions, audits=reopened.audits)
    assert _origin(source_snapshot(reopened), candidate) == _origin(source_snapshot(Archive(candidate.raw)), candidate)
