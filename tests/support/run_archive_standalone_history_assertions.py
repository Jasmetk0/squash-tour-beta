"""Typed history, owner and empty-Viewer boundary assertions for copy v2."""

from copy import deepcopy

from beta_engine.domain.run_branch_archive import Archive, decode, encode
from beta_engine.domain.run_archive_copy_metadata_source import EMPTY_ENTRY_COLLECTIONS, EMPTY_ENTRY_FINGERPRINT
from beta_engine.domain.run_revisions import VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND
from tests.support.run_archive_standalone_copy import (
    _assert_engine_and_effects, _assert_group_owners, _assert_historical_receipt,
    _assert_slot_owners, standalone_saved_group,
)
from tests.support.run_archive_standalone_history_copy import HISTORY_ADAPTER


def _identity_maps(preview):
    result = {}
    for item in preview["plan"]["identities"]:
        result.setdefault(item["kind"], {})[item["source_id"]] = item["target_id"]
    return result


def _mapped_branch(data, identities):
    expected = dict(data)
    for field, kind in (
        ("branch_id", "branch"), ("forked_from_branch_id", "branch"),
        ("forked_from_saved_revision_id", "revision"), ("saved_head_revision_id", "revision"),
    ):
        if field in expected:
            expected[field] = identities[kind].get(expected[field])
    return expected


def _mapped_run(data, identities):
    return {
        **data, "run_id": identities["run"][data["run_id"]],
        "viewer_branch_id": identities["branch"][data["viewer_branch_id"]],
    }


def _assert_branch_roster(source, copied, identities, boundary_id):
    assert len(source.branches) == len(copied.branches) == 3
    assert set(identities["branch"]) == {row.branch_id for row in source.branches}
    branches = {row.branch_id: row for row in copied.branches}
    assert set(branches) == set(identities["branch"].values())
    for original in source.branches:
        expected = _mapped_branch(original.model_dump(), identities)
        if original.branch_id == source.run.viewer_branch_id:
            expected["saved_head_revision_id"] = boundary_id
        assert branches[expected["branch_id"]].model_dump() == expected


def _assert_saved_summary(original, copied, identities, boundary_id):
    expected = deepcopy(decode(original.change_summary_json))
    expected["archive_copy_origin_revision_id"] = boundary_id
    if original.kind == VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND:
        change = expected["changes"][0]
        for field in ("previous_viewer_branch_id", "viewer_branch_id"):
            change[field] = identities["branch"][change[field]]
    if original.kind == "authoritative_simulation":
        content = decode(copied.payload_json)["content"]
        expected["simulation_fingerprint"] = content["simulation_slot_match_state"]["fingerprint"]
    assert encode(decode(copied.change_summary_json)) == encode(expected)


def _assert_saved_metadata(original, copied, identities):
    assert copied.run_id == identities["run"][original.run_id]
    assert copied.branch_id == identities["branch"][original.branch_id]
    assert copied.parent_revision_id == identities["revision"].get(original.parent_revision_id)
    assert (copied.sequence, copied.kind, copied.created_at) == (
        original.sequence, original.kind, original.created_at,
    )
    old_payload, payload = decode(original.payload_json), decode(copied.payload_json)
    assert payload["run"] == _mapped_run(old_payload["run"], identities)
    assert payload["branch"] == _mapped_branch(old_payload["branch"], identities)


def _assert_saved_history(source, copied, identities, boundary_id):
    assert len(copied.revisions) == len(source.revisions) + 1
    revisions = {row.revision_id: row for row in copied.revisions}
    assert set(revisions) == set(identities["revision"].values()) | {boundary_id}
    assert sum(row.parent_revision_id is None for row in copied.revisions) == 1
    for original in source.revisions:
        mapped = revisions[identities["revision"][original.revision_id]]
        _assert_saved_metadata(original, mapped, identities)
        _assert_saved_summary(original, mapped, identities, boundary_id)


def _assert_original_audits(source, copied, identities):
    assert len(copied.audits) == len(source.audits) + 1
    audits = {row.audit_event_id: row for row in copied.audits}
    for original in source.audits:
        payload = decode(original.payload_json)
        for field, kind in (
            ("base_saved_revision_id", "revision"), ("draft_id", "draft"),
            ("previous_viewer_branch_id", "branch"), ("viewer_branch_id", "branch"),
        ):
            payload[field] = identities[kind][payload[field]]
        expected = {
            **original.model_dump(),
            "audit_event_id": identities["audit"][original.audit_event_id],
            "run_id": identities["run"][original.run_id],
            "branch_id": identities["branch"][original.branch_id],
            "saved_revision_id": identities["revision"][original.saved_revision_id],
            "payload_json": encode(payload).decode(),
        }
        assert audits[expected["audit_event_id"]].model_dump() == expected


def _assert_boundary_audit(copied, preview, boundary):
    candidate = preview["candidate"]
    audit = next(row for row in copied.audits if row.audit_event_id == candidate["boundary_audit_id"])
    assert (audit.run_id, audit.branch_id, audit.saved_revision_id, audit.created_at) == (
        copied.run.run_id, copied.run.viewer_branch_id, boundary.revision_id, boundary.created_at,
    )
    assert audit.event_kind == "archive_copy_created"
    assert decode(audit.payload_json) == {
        "origin_manifest_digest": candidate["origin_manifest_digest"],
        "source_canonical_digest": candidate["source_canonical_digest"],
        "source_run_id": preview["source"]["run_id"],
        "copy_revision_id": boundary.revision_id,
        "copy_parent_revision_id": boundary.parent_revision_id,
        "plan_fingerprint": preview["plan"]["plan_fingerprint"],
    }


def _assert_empty_content(content):
    assert set(content) <= set(EMPTY_ENTRY_COLLECTIONS)
    for key, component in content.items():
        assert component == {"fingerprint": EMPTY_ENTRY_FINGERPRINT, EMPTY_ENTRY_COLLECTIONS[key]: []}


def _assert_empty_viewer_boundary(source, copied, preview, identities):
    branches = {row.branch_id: row for row in source.branches}
    old_revisions = {row.revision_id: row for row in source.revisions}
    viewer = branches[source.run.viewer_branch_id]
    parent = old_revisions[viewer.saved_head_revision_id]
    activation = old_revisions[source.run.activation_revision_id]
    boundary = next(row for row in copied.revisions
                    if row.revision_id == preview["candidate"]["boundary_revision_id"])
    assert boundary.branch_id == identities["branch"][viewer.branch_id]
    assert boundary.parent_revision_id == identities["revision"][parent.revision_id]
    assert boundary.sequence == parent.sequence + 1
    parent_content = decode(parent.payload_json)["content"]
    _assert_empty_content(parent_content)
    payload = decode(boundary.payload_json)
    assert encode(payload["content"]) == encode(parent_content)
    expected_run = _mapped_run(decode(activation.payload_json)["run"], identities)
    expected_run["display_name"] = preview["target_display_name"]
    assert payload["run"] == expected_run
    branch_metadata = {key: getattr(viewer, key) for key in (
        "branch_id", "display_name", "status", "forked_from_branch_id", "forked_from_saved_revision_id",
    )}
    assert payload["branch"] == _mapped_branch(branch_metadata, identities)
    assert decode(boundary.change_summary_json)["origin_manifest"]["adapter_version"] == HISTORY_ADAPTER
    assert copied.run.activation_revision_id == boundary.revision_id
    assert copied.envelope.selected_branch_id != boundary.branch_id
    assert copied.envelope.selected_head_revision_id == identities["revision"][source.envelope.selected_head_revision_id]
    assert preview["candidate"]["saved_head_revision_id"] == copied.envelope.selected_head_revision_id
    assert preview["candidate"]["saved_head_revision_id"] != boundary.revision_id
    _assert_boundary_audit(copied, preview, boundary)


def assert_standalone_history_copy_archive(source_raw, copied_raw, preview):
    source, copied = Archive(source_raw), Archive(copied_raw)
    identities = _identity_maps(preview)
    boundary_id = preview["candidate"]["boundary_revision_id"]
    assert preview["copy_adapter"] == HISTORY_ADAPTER
    assert copied.run.run_id != source.run.run_id
    assert copied.run.display_name == preview["target_display_name"]
    assert not source.checkpoints and not copied.checkpoints
    _assert_branch_roster(source, copied, identities, boundary_id)
    _assert_saved_history(source, copied, identities, boundary_id)
    _assert_original_audits(source, copied, identities)
    _assert_empty_viewer_boundary(source, copied, preview, identities)
    old_slots, old_row, old_group = standalone_saved_group(source)
    slots, row, group = standalone_saved_group(copied)
    owner = copied.run.run_id, copied.envelope.selected_branch_id
    _assert_slot_owners(old_slots, slots, *owner)
    _assert_group_owners(old_row, row, group, owner)
    _assert_engine_and_effects(old_group, group)
    _assert_historical_receipt(old_slots["commands"][0], slots["commands"][0])
    return copied
