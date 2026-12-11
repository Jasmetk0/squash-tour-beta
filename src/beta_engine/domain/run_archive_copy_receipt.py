"""Non-retryable historical evidence for a copied standalone simulation.

The original request hash remains a source claim. The target database's
request_fingerprint column holds a domain-separated digest of this explicit
derived receipt, never a reconstructed authoring-workspace command.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

ARCHIVE_COPY_RECEIPT_SCHEMA = "authoritative_simulation_archive_copy_receipt.v1"
ARCHIVE_COPY_RECEIPT_STATUS = "historical_archive_copy"
STANDALONE_COPY_ADAPTER = "standalone_match_archive_copy.v1"

ROW_FIELDS = (
    "run_id", "branch_id", "command_id", "request_fingerprint", "status",
    "result_json",
)
STATE_FIELDS = frozenset({
    "schema_version", "run_id", "branch_id", "workspace",
    "frozen_world_fingerprint", "result", "status",
})
RESULT_FIELDS = frozenset({
    "schema_version", "event_id", "match_id", "winner_player_id",
    "loser_player_id", "sets_won", "result_fingerprint",
    "match_input_fingerprint", "terminal_sporting_fingerprint",
})
MAPPED_RESULT_FIELDS = frozenset({
    "result_fingerprint", "match_input_fingerprint",
    "terminal_sporting_fingerprint",
})
WRAPPER_FIELDS = frozenset({
    "schema_version", "adapter_version", "retryable",
    "run_id", "branch_id", "command_id", "source_run_id", "source_branch_id",
    "source_request_fingerprint", "source_result_json", "target_result",
})


def _require(condition, message):
    if not condition:
        raise ValueError(f"Invalid archive-copy simulation receipt: {message}")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _identity(value):
    _require(isinstance(value, str), "identity must be text")
    _require(0 < len(value) <= 128 and bool(value.strip()), "identity is empty or too long")
    return value


def _fingerprint(value):
    _require(isinstance(value, str), "fingerprint must be text")
    _require(len(value) == 64, "fingerprint has the wrong length")
    _require(all(char in "0123456789abcdef" for char in value), "fingerprint is not SHA-256")
    return value


def _object(value, fields):
    _require(isinstance(value, dict), "expected an object")
    _require(set(value) == fields, "object fields are unsupported")
    return value


def _decode(raw):
    _require(isinstance(raw, str), "source result must preserve its JSON text")
    try:
        return json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid archive-copy simulation receipt JSON") from exc


def _complete_result(value):
    result = _object(value, RESULT_FIELDS)
    _require(result["schema_version"] == "standalone_match_commit.v1", "result schema is unsupported")
    for field in ("event_id", "match_id", "winner_player_id", "loser_player_id"):
        _identity(result[field])
    players = {result["winner_player_id"], result["loser_player_id"]}
    _require(len(players) == 2, "result requires two distinct players")
    scores = _object(result["sets_won"], players)
    for count in scores.values():
        _require(type(count) is int and count >= 0, "set counts must be nonnegative integers")
    for field in MAPPED_RESULT_FIELDS:
        _fingerprint(result[field])
    return result


def _complete_state(value):
    state = _object(value, STATE_FIELDS)
    _require(state["schema_version"] == "standalone_match_state.v1", "state schema is unsupported")
    _require(state["status"] == "complete", "only complete standalone results are portable")
    _require(state["workspace"] is None, "a historical copy cannot authorize an authoring workspace")
    _identity(state["run_id"])
    _identity(state["branch_id"])
    _fingerprint(state["frozen_world_fingerprint"])
    _complete_result(state["result"])
    return state


def _source_state(source_row):
    _object(source_row, set(ROW_FIELDS))
    for field in ("run_id", "branch_id", "command_id"):
        _identity(source_row[field])
    _fingerprint(source_row["request_fingerprint"])
    _require(source_row["status"] == "complete", "source command is not an original complete receipt")
    source = _complete_state(_decode(source_row["result_json"]))
    _require(
        (source["run_id"], source["branch_id"])
        == (source_row["run_id"], source_row["branch_id"]),
        "source result owner differs from its stored command",
    )
    return source


def _check_derivation(source, target):
    _require(source["run_id"] != target["run_id"], "copy must have a new Run")
    _require(source["branch_id"] != target["branch_id"], "copy must have a new Branch")
    def historical_result(state):
        return {
            key: value for key, value in state["result"].items()
            if key not in MAPPED_RESULT_FIELDS
        }
    _require(
        _canonical(historical_result(source)) == _canonical(historical_result(target)),
        "copy changed historical match identity, players, or score",
    )


def copy_standalone_command_receipt(source_row: dict, target_result: dict) -> dict:
    """Derive historical evidence after the typed content mapper binds both states.

    The mapper independently verifies world/input/result/terminal fingerprints.
    The complete source archive sealed by the copy origin proves this derivation;
    a receipt by itself is not evidence that the old workspace can be rebuilt.
    """
    source = _source_state(source_row)
    target = _complete_state(target_result)
    _check_derivation(source, target)
    wrapper = {
        "schema_version": ARCHIVE_COPY_RECEIPT_SCHEMA,
        "adapter_version": STANDALONE_COPY_ADAPTER,
        "retryable": False,
        "run_id": target["run_id"],
        "branch_id": target["branch_id"],
        "command_id": source_row["command_id"],
        "source_run_id": source_row["run_id"],
        "source_branch_id": source_row["branch_id"],
        "source_request_fingerprint": source_row["request_fingerprint"],
        "source_result_json": source_row["result_json"],
        "target_result": json.loads(_canonical(target)),
    }
    return {
        "run_id": target["run_id"],
        "branch_id": target["branch_id"],
        "command_id": source_row["command_id"],
        "request_fingerprint": _digest(wrapper),
        "status": ARCHIVE_COPY_RECEIPT_STATUS,
        "result_json": _canonical(wrapper),
    }


def _row_record(row):
    if isinstance(row, Mapping):
        return {key: row.get(key) for key in ROW_FIELDS}
    return {key: getattr(row, key) for key in ROW_FIELDS}


def _is_copy_receipt(record, payload):
    if record["status"] == ARCHIVE_COPY_RECEIPT_STATUS:
        return True
    if not isinstance(payload, dict):
        return False
    schema = payload.get("schema_version")
    return isinstance(schema, str) and schema.startswith(
        "authoritative_simulation_archive_copy_receipt."
    )


def _original_command(wrapper):
    return {
        "run_id": wrapper["source_run_id"],
        "branch_id": wrapper["source_branch_id"],
        "command_id": wrapper["command_id"],
        "request_fingerprint": wrapper["source_request_fingerprint"],
        "status": "complete",
        "result_json": wrapper["source_result_json"],
    }


def validate_archive_copy_command_receipt(row, *, payload=None):
    """Return checked derived evidence, or None for an ordinary command.

    Status or any version of the copy-receipt schema activates strict checking.
    Unknown versions and stripped status cannot fall through as legacy evidence.
    """
    actual = _row_record(row)
    if payload is None:
        payload = _decode(actual["result_json"])
    if not _is_copy_receipt(actual, payload):
        return None
    wrapper = _object(payload, WRAPPER_FIELDS)
    expected = copy_standalone_command_receipt(
        _original_command(wrapper), wrapper["target_result"]
    )
    _require(
        _canonical(actual) == _canonical(expected),
        "derived owner, status, result, or evidence digest differs",
    )
    return wrapper
