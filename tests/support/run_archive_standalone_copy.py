"""Shared real Saved and HTTP replay assertions for the narrow standalone copy."""

import hashlib
import json

from beta_engine.domain.run_branch_archive import Archive, decode, encode
from tests.api.test_saved_revision_history_api import _request

STANDALONE_ADAPTER = "standalone_match_archive_copy.v1"


def standalone_saved_group(archive):
    matches = [row for row in archive.revisions if row.kind == "authoritative_simulation"]
    assert len(matches) == 1
    content = decode(matches[0].payload_json)["content"]
    slots = content["simulation_slot_match_state"]
    assert len(slots["slots"]) == len(slots["groups"]) == 1
    group = slots["groups"][0]
    return slots, group, decode(group["payload_json"])


def _assert_engine_and_effects(source, copied):
    original_input = source["authoritative_input"]["engine_input"]
    assert encode(copied["authoritative_input"]["engine_input"]) == encode(original_input)
    assert encode(copied["result"]) == encode(source["result"])
    assert encode(copied["effects_policy"]) == encode(source["effects_policy"])
    for key in ("rally_log", "timeline_log", "stamina_log"):
        assert copied["result"][key] is not None
        assert encode(copied["result"][key]) == encode(source["result"][key])
    assert len(copied["result"]["rally_log"]["events"]) > 20
    assert {row["player_id"] for row in copied["effects"]} == {"P-A", "P-B"}
    # Only declared owner/hash links change; every sporting value and policy stays exact.
    links = {"run_id", "branch_id", "pre_match_sporting_fingerprint",
             "match_input_fingerprint", "authoritative_result_fingerprint"}
    old_effects = {row["player_id"]: row for row in source["effects"]}
    for effect in copied["effects"]:
        original = old_effects[effect["player_id"]]
        assert encode({key: value for key, value in effect.items() if key not in links}) == encode(
            {key: value for key, value in original.items() if key not in links}
        )


def _assert_historical_receipt(source, copied):
    receipt = decode(copied["result_json"])
    assert copied["status"] == "historical_archive_copy"
    assert receipt["schema_version"] == "authoritative_simulation_archive_copy_receipt.v1"
    assert receipt["adapter_version"] == STANDALONE_ADAPTER
    assert receipt["retryable"] is False
    assert receipt["command_id"] == copied["command_id"] == source["command_id"]
    assert receipt["source_run_id"] == source["run_id"]
    assert receipt["source_branch_id"] == source["branch_id"]
    assert receipt["source_request_fingerprint"] == source["request_fingerprint"]
    assert receipt["source_result_json"] == source["result_json"]
    assert (receipt["run_id"], receipt["branch_id"]) == (copied["run_id"], copied["branch_id"])
    target = receipt["target_result"]
    assert target["schema_version"] == "standalone_match_state.v1"
    assert target["status"] == "complete" and target["workspace"] is None
    assert (target["run_id"], target["branch_id"]) == (copied["run_id"], copied["branch_id"])
    canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert copied["request_fingerprint"] == hashlib.sha256(canonical).hexdigest()


def _assert_copy_history(source, copied):
    assert len(source.branches) == len(copied.branches) == 1
    assert len(source.revisions) == 2 and len(copied.revisions) == 3
    assert len(source.audits) == 1 and len(copied.audits) == 2
    assert not source.checkpoints and not copied.checkpoints
    assert source.run.run_id != copied.run.run_id
    assert source.run.viewer_branch_id != copied.run.viewer_branch_id
    assert copied.envelope.selected_branch_id == copied.run.viewer_branch_id
    assert {row.revision_id for row in source.revisions}.isdisjoint(
        row.revision_id for row in copied.revisions
    )


def _assert_slot_owners(old_slots, slots, run_id, branch_id):
    for collection in ("slots", "groups", "commands"):
        assert len(slots[collection]) == len(old_slots[collection]) == 1
        assert slots[collection][0]["run_id"] == run_id
        assert slots[collection][0]["branch_id"] == branch_id


def _assert_group_owners(old_row, row, group, owner):
    run_id, branch_id = owner
    for key in ("week_ordinal", "slot_id", "group_id", "match_id"):
        assert row[key] == old_row[key]
    assert group["authoritative_input"]["run_id"] == run_id
    assert group["authoritative_input"]["branch_id"] == branch_id
    assert row["match_input_fingerprint"] != old_row["match_input_fingerprint"]
    assert row["result_fingerprint"] != old_row["result_fingerprint"]
    for effect in group["effects"]:
        assert (effect["run_id"], effect["branch_id"]) == (run_id, branch_id)
        assert effect["match_input_fingerprint"] == row["match_input_fingerprint"]
        assert effect["authoritative_result_fingerprint"] == row["result_fingerprint"]


def assert_standalone_copy_archive(source_raw, copied_raw):
    source, copied = Archive(source_raw), Archive(copied_raw)
    _assert_copy_history(source, copied)
    old_slots, old_row, old_group = standalone_saved_group(source)
    slots, row, group = standalone_saved_group(copied)
    owner = copied.run.run_id, copied.run.viewer_branch_id
    _assert_slot_owners(old_slots, slots, *owner)
    _assert_group_owners(old_row, row, group, owner)
    _assert_engine_and_effects(old_group, group)
    _assert_historical_receipt(old_slots["commands"][0], slots["commands"][0])
    return copied


def assert_standalone_copy_replay(server, copied, original_replay, *, branch_id=None):
    run_id = copied.run.run_id
    if branch_id is None:
        branch_id = copied.run.viewer_branch_id
    _, row, group = standalone_saved_group(copied)
    root = server.base_url + f"/admin/runs/{run_id}/branches/{branch_id}/authoritative-simulation"
    status, state = _request("GET", root + "/standalone-match")
    assert status == 200 and state["status"] == "complete", state
    assert (state["run_id"], state["branch_id"]) == (run_id, branch_id)
    status, replay = _request("GET", root + "/match-replay?group_id=standalone-match-group-1")
    assert status == 200, replay
    expected = {
        **original_replay, "run_id": run_id, "branch_id": branch_id,
        "result_fingerprint": row["result_fingerprint"],
    }
    assert encode(replay) == encode(expected)
    assert replay["verified"] is True and replay["rng_rerun"] is False
    assert replay["replay_source"] == "stored_authoritative_events"
    status, context = _request("GET", root + "/match-replay/context?group_id=standalone-match-group-1")
    assert status == 200, context
    assert (context["run_id"], context["branch_id"]) == (run_id, branch_id)
    assert context["match_input_fingerprint"] == row["match_input_fingerprint"]
    assert context["snapshot_hash"] == group["authoritative_input"]["engine_input"]["snapshot_hash"]
    assert context["verified"] is True and context["rng_rerun"] is False
    return replay
