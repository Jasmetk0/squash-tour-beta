"""Pure copy-identity planning; no payload rewrite or installation is claimed."""

from copy import deepcopy
from dataclasses import FrozenInstanceError
import json

import pytest

from beta_engine.domain import run_archive_copy_identity as planning
from beta_engine.domain.run_archive_copy_identity import plan_archive_copy_identities
from beta_engine.domain.run_branch_archive import Archive, ArchiveError, decode, encode, pack
from beta_engine.domain.run_revisions import (
    branch_fork_materialized_audit_payload,
    branch_fork_materialized_change_summary,
    branch_restore_saved_revision_change_summary,
    saved_revision_checkpoint_content_hash,
    saved_revision_content_hash,
    viewer_branch_saved_revision_change_summary,
    viewer_branch_saved_revision_payload,
)
from tests.domain.test_run_branch_archive import minimal as minimal

pytestmark = pytest.mark.pr_critical


def _revision(values, payload, summary, created_at):
    return {
        **values,
        "content_hash_algorithm": "sha256",
        "content_hash": saved_revision_content_hash(
            **values, payload=payload, change_summary=summary,
        ),
        "payload_json": encode(payload).decode(),
        "change_summary_json": encode(summary).decode(),
        "created_at": created_at,
    }


@pytest.fixture
def saved_history(minimal):
    data = deepcopy(minimal)
    data["full_run"] = True
    payload = viewer_branch_saved_revision_payload(
        base_payload=decode(data["revisions"][0]["payload_json"]),
        run_id="run", display_name="Archive", run_status="working",
        timeline_start_season=2000, timeline_end_season=2049,
        branch_id="fork", branch_display_name="Timeline 2", branch_status="active",
        forked_from_branch_id="branch", forked_from_saved_revision_id="root",
        viewer_branch_id="fork",
    )
    data["revisions"].append(_revision(
        {
            "revision_id": "viewer-save", "run_id": "run", "branch_id": "fork",
            "sequence": 2, "parent_revision_id": "root",
            "kind": "viewer_branch_selection", "payload_schema_version": "run_saved_revision_v1",
        },
        payload,
        viewer_branch_saved_revision_change_summary(
            previous_viewer_branch_id="branch", viewer_branch_id="fork",
        ),
        "2026-10-31 00:00:00",
    ))
    data["branches"].append({
        "branch_id": "fork", "display_name": "Timeline 2", "status": "active",
        "branch_seed": None, "forked_from_branch_id": "branch",
        "forked_from_saved_revision_id": "root",
        "saved_head_revision_id": "viewer-save", "metadata_json": "{}", "role": "included",
    })
    data["audits"].append({
        "audit_event_id": "audit-save", "run_id": "run", "branch_id": "fork",
        "saved_revision_id": "viewer-save", "event_kind": "saved_revision_created",
        "payload_json": encode({
            "base_saved_revision_id": "root", "draft_id": "historical-draft",
            "saved_draft_version": 1, "previous_viewer_branch_id": "branch",
            "viewer_branch_id": "fork",
        }).decode(),
        "created_at": "2026-10-31 00:00:00",
    })
    data["run"].update(viewer_branch_id="fork", activation_revision_id="viewer-save")
    return data


@pytest.fixture
def restored_history(saved_history):
    data = deepcopy(saved_history)
    payload = decode(data["revisions"][-1]["payload_json"])
    payload["run"]["viewer_branch_id"] = "branch"
    data["revisions"].append(_revision(
        {
            "revision_id": "restore", "run_id": "run", "branch_id": "fork",
            "sequence": 3, "parent_revision_id": "viewer-save",
            "kind": "branch_restore", "payload_schema_version": "run_saved_revision_v1",
        },
        payload,
        branch_restore_saved_revision_change_summary(
            previous_head_revision_id="viewer-save", target_saved_revision_id="root",
            previous_viewer_branch_id="fork", restored_viewer_branch_id="branch",
        ),
        "2026-11-01 00:00:00",
    ))
    checkpoint = {
        "checkpoint_id": "before-restore", "run_id": "run", "branch_id": "fork",
        "saved_revision_id": "viewer-save", "target_saved_revision_id": "root",
        "restore_saved_revision_id": "restore", "kind": "pre_restore_saved_revision",
        "draft_id": "historical-draft", "draft_version": 2, "viewer_branch_id": "fork",
    }
    data["checkpoints"].append({
        **checkpoint,
        "content_hash_algorithm": "sha256",
        "content_hash": saved_revision_checkpoint_content_hash(**checkpoint),
        "created_at": "2026-11-01 00:00:00",
    })
    data["audits"].insert(0, {
        "audit_event_id": "audit-restore", "run_id": "run", "branch_id": "fork",
        "saved_revision_id": "restore", "event_kind": "branch_restored",
        "payload_json": encode({
            "checkpoint_id": "before-restore", "previous_saved_head_revision_id": "viewer-save",
            "target_saved_revision_id": "root", "previous_viewer_branch_id": "fork",
            "viewer_branch_id": "branch", "draft_id": "historical-draft",
            "previous_draft_version": 2, "draft_version": 3, "explicit_confirmation": True,
        }).decode(),
        "created_at": "2026-11-01 00:00:00",
    })
    data["branches"][1]["saved_head_revision_id"] = "restore"
    data["run"].update(viewer_branch_id="branch", activation_revision_id="restore")
    return data


def _plan(data, *, command="copy-request-1", name="Independent copy"):
    return plan_archive_copy_identities(
        pack(**data), command_id=command, target_display_name=name,
    )


def test_inventory_is_complete_canonical_and_preserves_shared_history(restored_history):
    plan = _plan(restored_history)
    expected = {
        "run": {"run"}, "branch": {"branch", "fork"},
        "revision": {"root", "viewer-save", "restore"},
        "audit": {"audit-save", "audit-restore"}, "checkpoint": {"before-restore"},
        "draft": {"historical-draft"},
    }
    for kind, source_ids in expected.items():
        assert set(plan.mapping_for(kind)) == source_ids
    assert len(plan.identities) == sum(map(len, expected.values()))
    assert len({entry.target_id for entry in plan.identities}) == len(plan.identities)
    assert not {entry.target_id for entry in plan.identities} & {
        entry.source_id for entry in plan.identities
    }
    assert all(1 <= len(entry.target_id) <= 128 for entry in plan.identities)
    assert plan.target_run_id == plan.target_id("run", "run")
    # Both Branches reference the same root; its one identity is allocated once.
    assert list(plan.mapping_for("revision")).count("root") == 1
    assert plan == _plan(deepcopy(restored_history))


def test_source_and_entire_plan_are_immutable_and_preview_owns_its_dicts(saved_history):
    raw = pack(**saved_history)
    before = bytes(raw)
    plan = plan_archive_copy_identities(
        raw, command_id="copy-request-1", target_display_name="New current name",
    )
    assert raw == before == plan.source_raw
    assert decode(Archive(plan.source_raw).revisions[0].payload_json)["run"]["display_name"] == "Archive"
    assert Archive(plan.source_raw).revisions[-1].created_at == "2026-10-31 00:00:00"
    fingerprint = plan.fingerprint
    with pytest.raises(FrozenInstanceError):
        plan.target_display_name = "Mutation"
    with pytest.raises(FrozenInstanceError):
        plan.identities[0].target_id = "Mutation"
    with pytest.raises(TypeError):
        plan.identities[0] = plan.identities[-1]
    copy = plan.mapping_for("revision")
    copy["root"] = "Mutation"
    preview = plan.to_dict()
    preview["identities"][0]["target_id"] = "Mutation"
    assert plan.target_id("revision", "root") != "Mutation"
    assert plan.fingerprint == fingerprint
    assert "source_raw" not in plan.to_dict()
    assert "derived_archive_digest" not in plan.to_dict()
    assert "can_copy" not in plan.to_dict()
    assert plan.to_dict()["stage"] == "identity_planning_only"
    json.dumps(plan.to_dict())


def test_plan_binds_exact_source_command_and_proposed_name_without_renaming_history(saved_history):
    first = _plan(saved_history)
    renamed = _plan(saved_history, name="A different planned name")
    other_command = _plan(saved_history, command="copy-request-2")
    raw = pack(**saved_history)
    reformatted = json.dumps(decode(raw), indent=2).encode()
    other_bytes = plan_archive_copy_identities(
        reformatted, command_id="copy-request-1", target_display_name="Independent copy",
    )
    assert first.identities == renamed.identities
    assert first.fingerprint != renamed.fingerprint
    assert first.identities != other_command.identities
    assert first.fingerprint != other_command.fingerprint
    assert first.archive_digest != other_bytes.archive_digest
    assert first.identities != other_bytes.identities
    assert first.fingerprint != other_bytes.fingerprint
    assert first.source_raw == renamed.source_raw == raw


def test_equal_source_strings_in_different_namespaces_get_distinct_targets(minimal):
    data = deepcopy(minimal)
    data["full_run"] = True
    data["run"]["run_id"] = "branch"
    source = data["revisions"][0]
    payload = decode(source["payload_json"])
    payload["run"]["run_id"] = "branch"
    values = {
        key: source[key] for key in (
            "revision_id", "run_id", "branch_id", "sequence", "parent_revision_id",
            "kind", "payload_schema_version",
        )
    }
    values["run_id"] = "branch"
    data["revisions"][0] = _revision(
        values, payload, decode(source["change_summary_json"]), source["created_at"],
    )
    plan = _plan(data)
    assert plan.target_id("run", "branch") != plan.target_id("branch", "branch")


def test_materialized_fork_audit_draft_is_inventoried_without_rewriting_provenance(saved_history):
    data = deepcopy(saved_history)
    source = data["revisions"][-1]
    values = {
        key: source[key] for key in (
            "revision_id", "run_id", "branch_id", "sequence", "parent_revision_id",
            "kind", "payload_schema_version",
        )
    }
    values["kind"] = "branch_fork_materialized"
    data["revisions"][-1] = _revision(
        values, decode(source["payload_json"]),
        branch_fork_materialized_change_summary(
            source_branch_id="branch", source_saved_revision_id="root",
            ranking_fingerprint=None, initial_world_fingerprint=None,
        ),
        source["created_at"],
    )
    audit = data["audits"][0]
    audit["event_kind"] = "branch_fork_materialized_created"
    audit["payload_json"] = encode(branch_fork_materialized_audit_payload(
        source_branch_id="branch", source_saved_revision_id="root",
        saved_revision_content_hash=data["revisions"][-1]["content_hash"],
        working_draft_id="materialized-draft", viewer_branch_id="fork",
        command_id="original-fork-command",
    )).decode()
    plan = _plan(data)
    assert set(plan.mapping_for("draft")) == {"materialized-draft"}
    assert "original-fork-command" not in {entry.source_id for entry in plan.identities}
    assert decode(Archive(plan.source_raw).audits[0].payload_json)["command_id"] == "original-fork-command"


@pytest.mark.parametrize("field,value", [
    ("base_saved_revision_id", "missing-revision"),
    ("previous_viewer_branch_id", "missing-branch"),
    ("viewer_branch_id", "missing-branch"),
])
def test_known_audit_references_cannot_leave_the_declared_archive(saved_history, field, value):
    data = deepcopy(saved_history)
    audit = data["audits"][0]
    payload = decode(audit["payload_json"])
    payload[field] = value
    audit["payload_json"] = encode(payload).decode()
    with pytest.raises(ArchiveError) as raised:
        _plan(data)
    assert raised.value.code == "missing_copy_reference"


@pytest.mark.parametrize("variant", ["kind", "extra", "missing", "draft"])
def test_unknown_or_incomplete_audit_reference_shapes_fail_closed(saved_history, variant):
    data = deepcopy(saved_history)
    audit = data["audits"][0]
    payload = decode(audit["payload_json"])
    if variant == "kind":
        audit["event_kind"] = "future_copy_source"
    elif variant == "extra":
        payload["future_required_revision_id"] = "root"
    elif variant == "missing":
        del payload["draft_id"]
    else:
        payload["draft_id"] = ""
    audit["payload_json"] = encode(payload).decode()
    with pytest.raises(ArchiveError) as raised:
        _plan(data)
    expected = {
        "kind": "unsupported_copy_audit", "extra": "unsupported_copy_audit_fields",
        "missing": "unsupported_copy_audit_fields", "draft": "invalid_copy_reference",
    }
    assert raised.value.code == expected[variant]


@pytest.mark.parametrize("allocated", ["constant-target", "root"])
def test_allocation_collisions_and_invalid_ids_fail_closed(minimal, monkeypatch, allocated):
    data = {**minimal, "full_run": True}
    monkeypatch.setattr(planning, "_new_identity", lambda *_args: allocated)
    with pytest.raises(ArchiveError) as raised:
        _plan(data)
    assert raised.value.code == "copy_identity_collision"


def test_a_unique_target_cannot_reuse_any_source_namespace_identity(minimal, monkeypatch):
    data = {**minimal, "full_run": True}
    monkeypatch.setattr(
        planning, "_new_identity",
        lambda _namespace, kind, _source_id: "root" if kind == "run" else f"new-{kind}",
    )
    with pytest.raises(ArchiveError) as raised:
        _plan(data)
    assert raised.value.code == "copy_identity_collision"


def test_invalid_allocated_identity_fails_even_without_a_collision(minimal, monkeypatch):
    data = {**minimal, "full_run": True}
    monkeypatch.setattr(
        planning, "_new_identity",
        lambda _namespace, kind, _source_id: kind + "-" + "x" * 129,
    )
    with pytest.raises(ArchiveError) as raised:
        _plan(data)
    assert raised.value.code == "invalid_copy_identity"


@pytest.mark.parametrize("command", ["", " padded ", "x" * 129, 10])
def test_invalid_copy_command_is_rejected(minimal, command):
    with pytest.raises(ArchiveError) as raised:
        _plan({**minimal, "full_run": True}, command=command)
    assert raised.value.code == "invalid_copy_command"


@pytest.mark.parametrize("name", ["", " padded ", "x" * 257, None])
def test_invalid_or_unnormalized_planned_name_is_rejected(minimal, name):
    with pytest.raises(ArchiveError) as raised:
        _plan({**minimal, "full_run": True}, name=name)
    assert raised.value.code == "invalid_copy_name"


def test_partial_or_mutable_input_cannot_be_a_complete_identity_plan(minimal):
    raw = pack(**minimal)
    with pytest.raises(ArchiveError) as raised:
        plan_archive_copy_identities(raw, command_id="copy", target_display_name="Copy")
    assert raised.value.code == "unsupported_copy_scope"
    with pytest.raises(ArchiveError) as raised:
        plan_archive_copy_identities(bytearray(raw), command_id="copy", target_display_name="Copy")
    assert raised.value.code == "invalid_copy_source"


def test_missing_map_is_not_guessed_and_source_integrity_is_rechecked(saved_history):
    plan = _plan(saved_history)
    with pytest.raises(ArchiveError) as raised:
        plan.target_id("revision", "outside-history")
    assert raised.value.code == "missing_copy_identity"
    with pytest.raises(ArchiveError) as raised:
        plan.mapping_for("player")
    assert raised.value.code == "unknown_copy_identity_kind"
    with pytest.raises(ArchiveError):
        plan_archive_copy_identities(
            plan.source_raw[:-5], command_id="copy", target_display_name="Copy",
        )
