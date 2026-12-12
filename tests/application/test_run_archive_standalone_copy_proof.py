"""Fail-closed copy proofs from one real two-player match archive.

The module fixture executes the production HTTP/SQLite writer once. Mutations
below exercise pure source and sealed-origin validation without repeated engine
runs or target-database installation.
"""
from __future__ import annotations

from copy import deepcopy

import pytest

from beta_engine.application.run_archive_supported_copy_service import build_supported_archive_copy
from beta_engine.domain.run_archive_copy_identity import plan_archive_copy_identities
from beta_engine.domain.run_archive_copy_metadata import build_metadata_only_archive_copy
from beta_engine.domain.run_archive_copy_metadata_source import source_snapshot
from beta_engine.domain.run_archive_copy_origin import validate_copy_origin_records
from beta_engine.domain.run_archive_copy_receipt import validate_archive_copy_command_receipt
from beta_engine.domain.run_archive_copy_standalone import build_standalone_archive_copy
from beta_engine.domain.run_branch_archive import Archive, ArchiveError, decode, digest, encode, pack
from beta_engine.domain.run_revisions import saved_revision_content_hash
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_run_branch_archive_api import manual_match
from tests.api.test_saved_revision_history_api import ApiServer
from tests.application.test_run_archive_metadata_copy_service import _full_export
from tests.domain.test_run_archive_copy_identity import saved_history as saved_history
from tests.domain.test_run_branch_archive import minimal as minimal
from tests.support.run_archive_standalone_copy import assert_standalone_copy_archive

pytestmark = pytest.mark.pr_critical
CREATED_AT = "2026-12-11 12:00:00"


@pytest.fixture(scope="module")
def standalone_raw(tmp_path_factory):
    directory = tmp_path_factory.mktemp("standalone-origin-proof")
    database = directory / "source.db"
    with pytest.MonkeyPatch.context() as environment:
        environment.delenv(ENVIRONMENT_VARIABLE, raising=False)
        with ApiServer(database_url=f"sqlite:///{database}") as server:
            run_id, branch_id, _, _ = manual_match(server)
            raw = _full_export(server, run_id, branch_id)
        server.app.state.runtime.repository._engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        database.with_name(database.name + suffix).unlink(missing_ok=True)
    assert not database.exists()
    return raw


def _plan(raw):
    return plan_archive_copy_identities(
        raw, command_id="standalone-proof", target_display_name="Verified standalone copy",
    )


@pytest.fixture(scope="module")
def standalone_candidate(standalone_raw):
    return build_standalone_archive_copy(_plan(standalone_raw), created_at=CREATED_AT)


def _played(data):
    return next(row for row in data["revisions"] if row["kind"] == "authoritative_simulation")


def _rehash_saved(row, payload):
    summary = decode(row["change_summary_json"])
    if row["kind"] == "authoritative_simulation":
        summary["simulation_fingerprint"] = payload["content"]["simulation_slot_match_state"]["fingerprint"]
    row["payload_json"] = encode(payload).decode()
    row["change_summary_json"] = encode(summary).decode()
    values = {key: row[key] for key in (
        "revision_id", "run_id", "branch_id", "sequence", "parent_revision_id",
        "kind", "payload_schema_version",
    )}
    row["content_hash"] = saved_revision_content_hash(
        **values, payload=payload, change_summary=summary,
    )


def _rehash_simulation(component):
    component["fingerprint"] = digest(encode({
        key: value for key, value in component.items() if key != "fingerprint"
    }))


def _unknown_result_reference(group, row):
    group["result"]["future_run_id"] = "unmapped-source-owner"


def _coerced_engine_age(group, row):
    player = group["authoritative_input"]["engine_input"]["context"]["player_a"]["player"]
    player["age"] = str(player["age"])


def _foreign_group_owner(group, row):
    group["authoritative_input"]["run_id"] = "foreign-run"


def _wrong_group_hash(group, row):
    row["match_input_fingerprint"] = "0" * 64


def _changed_match_effect(group, row):
    group["effects"][0]["form_delta"] += 1


@pytest.mark.parametrize("mutate", [
    pytest.param(_unknown_result_reference, id="unknown-embedded-reference"),
    pytest.param(_coerced_engine_age, id="coerced-engine-scalar"),
    pytest.param(_foreign_group_owner, id="foreign-group-owner"),
    pytest.param(_wrong_group_hash, id="wrong-protected-input-fingerprint"),
    pytest.param(_changed_match_effect, id="changed-recorded-effect"),
])
def test_rehashed_source_cannot_add_unknown_refs_or_rewrite_match_authority(standalone_raw, mutate):
    data = source_snapshot(Archive(standalone_raw))
    saved = _played(data)
    payload = decode(saved["payload_json"])
    component = payload["content"]["simulation_slot_match_state"]
    row = component["groups"][0]
    group = decode(row["payload_json"])
    mutate(group, row)
    row["payload_json"] = encode(group).decode()
    _rehash_simulation(component)
    _rehash_saved(saved, payload)
    raw = pack(**data)
    # This is a structurally valid archive with a newly authenticated Saved hash.
    # The typed copy boundary must still reject unsupported or false inner facts.
    assert Archive(raw).run.run_id == Archive(standalone_raw).run.run_id
    with pytest.raises(ArchiveError) as error:
        build_standalone_archive_copy(_plan(raw), created_at=CREATED_AT)
    assert error.value.code == "unsupported_standalone_copy_source"


def test_rehashed_nonempty_auxiliary_authority_is_not_silently_discarded(standalone_raw):
    data = source_snapshot(Archive(standalone_raw))
    saved = _played(data)
    payload = decode(saved["payload_json"])
    component = payload["content"]["simulation_slot_match_state"]
    component["authorities"] = [{"run_id": data["run"]["run_id"], "future_id": "unmapped"}]
    _rehash_simulation(component)
    _rehash_saved(saved, payload)
    with pytest.raises(ArchiveError, match="nonempty authorities"):
        build_standalone_archive_copy(_plan(pack(**data)), created_at=CREATED_AT)


def test_real_source_copy_has_complete_sealed_history_without_source_database(
    standalone_raw, standalone_candidate,
):
    copied = assert_standalone_copy_archive(standalone_raw, standalone_candidate.raw)
    validate_copy_origin_records(revisions=copied.revisions, audits=copied.audits)
    assert build_standalone_archive_copy(
        _plan(standalone_raw), created_at=CREATED_AT,
    ).raw == standalone_candidate.raw


def _alter_copied_group(payload):
    component = payload["content"]["simulation_slot_match_state"]
    row = component["groups"][0]
    group = decode(row["payload_json"])
    group["result"]["future_run_id"] = "hidden-foreign-reference"
    row["payload_json"] = encode(group).decode()
    _rehash_simulation(component)


def _alter_copied_receipt(payload):
    component = payload["content"]["simulation_slot_match_state"]
    row = component["commands"][0]
    wrapper = decode(row["result_json"])
    wrapper["source_request_fingerprint"] = "f" * 64
    row["result_json"] = encode(wrapper).decode()
    row["request_fingerprint"] = digest(encode(wrapper))
    assert validate_archive_copy_command_receipt(row) is not None
    _rehash_simulation(component)


@pytest.mark.parametrize("mutate", [
    pytest.param(_alter_copied_group, id="rehashed-opaque-group-data"),
    pytest.param(_alter_copied_receipt, id="self-consistent-forged-source-request-claim"),
])
def test_rehashing_copied_match_cannot_detach_it_from_original_source(
    standalone_candidate, mutate,
):
    data = source_snapshot(Archive(standalone_candidate.raw))
    saved = _played(data)
    payload = decode(saved["payload_json"])
    mutate(payload)
    _rehash_saved(saved, payload)
    with pytest.raises(ArchiveError, match="copied record differs"):
        Archive(pack(**data))


def test_unhashed_copied_audit_and_time_still_require_the_source_witness(standalone_candidate):
    original = source_snapshot(Archive(standalone_candidate.raw))
    changed_time = deepcopy(original)
    _played(changed_time)["created_at"] = "2026-12-12 00:00:00"
    with pytest.raises(ArchiveError, match="copied record differs"):
        Archive(pack(**changed_time))

    changed_audit = deepcopy(original)
    audit = next(row for row in changed_audit["audits"] if row["event_kind"] == "saved_revision_created")
    payload = decode(audit["payload_json"])
    payload["saved_draft_version"] += 1
    audit["payload_json"] = encode(payload).decode()
    with pytest.raises(ArchiveError, match="copied record differs"):
        Archive(pack(**changed_audit))


def test_metadata_adapter_keeps_exact_legacy_candidate_and_shared_history(saved_history):
    raw = pack(**saved_history)
    plan = _plan(raw)
    legacy = build_metadata_only_archive_copy(plan, created_at=CREATED_AT)
    selected = build_supported_archive_copy(
        raw, command_id=plan.command_id, target_display_name=plan.target_display_name,
        created_at=CREATED_AT,
    )
    assert selected.adapter_version == "metadata_only_archive_copy.v1"
    assert selected.candidate.raw == legacy.raw
    copied = Archive(selected.candidate.raw)
    boundary = next(row for row in copied.revisions if row.revision_id == legacy.boundary_revision_id)
    manifest = decode(boundary.change_summary_json)["origin_manifest"]
    assert manifest["adapter_version"] == "metadata_only_archive_copy.v1"
    assert len(copied.branches) == 2
    assert raw == pack(**saved_history)
