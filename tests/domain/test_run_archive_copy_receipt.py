"""Contract tests for historical copy evidence, without a simulation workspace."""

from copy import deepcopy
import json

import pytest

from beta_engine.domain.run_archive_copy_receipt import (
    copy_standalone_command_receipt, validate_archive_copy_command_receipt,
)
from beta_engine.domain.run_branch_archive import digest, encode

pytestmark = pytest.mark.pr_critical


def _source_and_target():
    result = {
        "schema_version": "standalone_match_commit.v1",
        "event_id": "standalone-match",
        "match_id": "standalone-match-1",
        "winner_player_id": "P-A",
        "loser_player_id": "P-B",
        "sets_won": {"P-A": 3, "P-B": 1},
        "result_fingerprint": "1" * 64,
        "match_input_fingerprint": "2" * 64,
        "terminal_sporting_fingerprint": "3" * 64,
    }
    source = {
        "schema_version": "standalone_match_state.v1",
        "run_id": "source-run", "branch_id": "source-branch",
        "workspace": None, "frozen_world_fingerprint": "4" * 64,
        "result": result, "status": "complete",
    }
    # The original JSON text is intentionally not the derived canonical encoding.
    raw = json.dumps(source, indent=2)
    row = {
        "run_id": "source-run", "branch_id": "source-branch", "command_id": "played",
        "request_fingerprint": "5" * 64, "status": "complete", "result_json": raw,
    }
    target = deepcopy(source)
    target.update(run_id="copied-run", branch_id="copied-branch",
                  frozen_world_fingerprint="6" * 64)
    target["result"].update(result_fingerprint="7" * 64,
                            match_input_fingerprint="8" * 64,
                            terminal_sporting_fingerprint="9" * 64)
    return row, target


def _rehashed(row, wrapper):
    return {
        **row, "request_fingerprint": digest(encode(wrapper)),
        "result_json": encode(wrapper).decode(),
    }


def test_derived_receipt_retains_source_text_without_inventing_a_workspace():
    source, target = _source_and_target()
    before = deepcopy((source, target))
    copied = copy_standalone_command_receipt(source, target)
    wrapper = validate_archive_copy_command_receipt(copied)
    assert (source, target) == before
    assert wrapper["source_result_json"] == source["result_json"]
    assert wrapper["source_request_fingerprint"] == source["request_fingerprint"]
    assert copied["request_fingerprint"] != source["request_fingerprint"]
    assert copied["status"] == "historical_archive_copy"
    assert wrapper["retryable"] is False
    assert "target_request_fingerprint" not in wrapper
    assert "_request_evidence" not in wrapper
    assert wrapper["target_result"]["workspace"] is None
    assert validate_archive_copy_command_receipt(source) is None
    target["result"]["sets_won"]["P-A"] = 0
    assert json.loads(copied["result_json"])["target_result"]["result"]["sets_won"]["P-A"] == 3


@pytest.mark.parametrize("field,value", (
    ("retryable", True),
    ("retryable", 0),
    ("schema_version", "authoritative_simulation_archive_copy_receipt.v2"),
    ("adapter_version", "future_adapter.v2"),
    ("run_id", "foreign-run"),
))
def test_rehashed_wrapper_cannot_change_version_owner_or_retry_authority(field, value):
    source, target = _source_and_target()
    copied = copy_standalone_command_receipt(source, target)
    wrapper = json.loads(copied["result_json"])
    wrapper[field] = value
    with pytest.raises(ValueError, match="archive-copy simulation receipt"):
        validate_archive_copy_command_receipt(_rehashed(copied, wrapper))


def test_derived_schema_cannot_be_downgraded_to_an_ordinary_complete_command():
    source, target = _source_and_target()
    copied = copy_standalone_command_receipt(source, target)
    copied["status"] = "complete"
    with pytest.raises(ValueError, match="archive-copy simulation receipt"):
        validate_archive_copy_command_receipt(copied)


def test_typed_historical_score_does_not_accept_boolean_coercion():
    source, target = _source_and_target()
    value = json.loads(source["result_json"])
    value["result"]["sets_won"]["P-B"] = True
    source["result_json"] = encode(value).decode()
    with pytest.raises(ValueError, match="set counts"):
        copy_standalone_command_receipt(source, target)
