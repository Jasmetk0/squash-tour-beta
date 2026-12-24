"""Decode the shared Saved Revision Run Package component without a database."""

import hashlib
from collections import OrderedDict
from threading import Lock

from pydantic_core import to_json

from beta_engine.domain.canonical_records import internal_step
from beta_engine.domain.run_packages import RunPackageState

RUN_PACKAGE_COMPONENT_KEY = "run_package_state"
_KNOWN_FINGERPRINTS = 64
_fingerprints: OrderedDict[bytes, str] = OrderedDict()
_lock = Lock()


def package_state_fingerprint(state: RunPackageState) -> str:
    """``state.fingerprint``, computed once per content.

    Every Saved Revision holds the complete Run Package state, about 60 MB for an
    Earth world, and one lineage check or fork hashes the same content for each of
    them. The key is the SHA-256 of the state's complete current JSON, written by
    the same serializer as ``model_dump(mode="json")``. It does not depend on where
    the object came from, so other content always gets its own fingerprint. Only
    digests are kept. An internal Gen II step, like an independent Replay, always
    computes the fingerprint itself.
    """
    if type(state) is not RunPackageState or internal_step.get():
        return state.fingerprint
    try:
        key = hashlib.sha256(to_json(state)).digest()
    except ValueError:  # e.g. a lone surrogate: the original path decides
        return state.fingerprint
    with _lock:
        known = _fingerprints.get(key)
        if known is not None:
            _fingerprints.move_to_end(key)
            return known
    fingerprint = state.fingerprint
    with _lock:
        _fingerprints[key] = fingerprint
        while len(_fingerprints) > _KNOWN_FINGERPRINTS:
            _fingerprints.popitem(last=False)
    return fingerprint


def load_saved_run_package_state(
    payload: dict, *, run_id: str, branch_id: str
) -> RunPackageState | None:
    component = payload.get("content", {}).get(RUN_PACKAGE_COMPONENT_KEY)
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {"fingerprint", "state"}:
        raise ValueError("Invalid Saved Revision Run Package component")
    state = RunPackageState.model_validate(component["state"])
    if (state.run_id, state.branch_id, package_state_fingerprint(state)) != (
        run_id,
        branch_id,
        component["fingerprint"],
    ):
        raise ValueError("Saved Run Package state identity or fingerprint mismatch")
    return state
