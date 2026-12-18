"""Canonical Saved projection and prepared journal materialization for native forks."""

from beta_engine.domain.native_fork_runtime import ForkRuntimeCommand, NativeForkRuntime
from beta_engine.domain.run_revisions import canonical_json
from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt

KEY = "native_fork_runtime"
SAVED_SCHEMA = "native_fork_saved_root.v2"


def component(runtime):
    return {
        "state": runtime.model_dump(mode="json"),
        "fingerprint": runtime.fingerprint,
    }


def commit_prepared(previous, candidate, request, result, version):
    return NativeForkRuntime.model_validate_json(
        candidate.model_copy(
            update={
                "tour": candidate.tour.model_copy(
                    update={
                        "receipts": candidate.tour.receipts
                        + (
                            CalendarTourReceipt(
                                command_id=request.command.command_id,
                                request=request.model_dump(mode="json"),
                                result=result,
                            ),
                        )
                    }
                ),
                "journal": previous.journal
                + (
                    ForkRuntimeCommand(
                        draft_version_before=version,
                        request=request.model_dump(mode="json"),
                        result=result,
                    ),
                ),
            }
        ).model_dump_json()
    )


def require_runtime_component(payload):
    raw = payload.get("content", {}).get(KEY)
    if not isinstance(raw, dict) or set(raw) != {"state", "fingerprint"}:
        raise ValueError("Malformed native fork runtime component")
    return raw


def decode_runtime_state(state_json, expected_fingerprint):
    runtime = NativeForkRuntime.model_validate_json(state_json)
    if runtime.fingerprint != expected_fingerprint:
        raise ValueError("Native fork runtime fingerprint differs")
    return runtime


def load_staged_runtime(payload):
    """Decode a fork component inside an already authenticated Saved envelope."""
    raw = require_runtime_component(payload)
    return decode_runtime_state(canonical_json(raw["state"]).encode("utf-8"), raw["fingerprint"])
