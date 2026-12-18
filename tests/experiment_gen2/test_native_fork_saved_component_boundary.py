"""The shared fork Saved encoder must not load a legacy database writer."""

import subprocess
import sys


def test_native_fork_saved_encoder_without_orm():
    code = """
import sys

class NoPersistence:
    def find_spec(self, name, *_):
        if name.split(".")[0] == "sqlalchemy" or name.startswith(
            "beta_engine.infrastructure.db"
        ):
            raise AssertionError(name)

sys.meta_path.insert(0, NoPersistence())
from beta_engine.domain.native_fork_saved_component import KEY, SAVED_SCHEMA, component, load_staged_runtime

class Runtime:
    fingerprint = "exact-runtime-fingerprint"

    def model_dump(self, *, mode):
        assert mode == "json"
        return {"owned": "saved-state"}

for malformed in ({}, {"content": {KEY: {"state": {}, "fingerprint": "bad", "extra": True}}}):
    try:
        load_staged_runtime(malformed)
    except ValueError as exc:
        assert str(exc) == "Malformed native fork runtime component"
    else:
        raise AssertionError("malformed staged component was accepted")

assert KEY == "native_fork_runtime"
assert SAVED_SCHEMA == "native_fork_saved_root.v2"
assert component(Runtime()) == {
    "state": {"owned": "saved-state"},
    "fingerprint": "exact-runtime-fingerprint",
}
"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_legacy_and_l5_share_exact_functions():
    from beta_engine.domain import native_fork_saved_component as pure
    from beta_engine.experiment_gen2 import native_fork_draft, native_fork_restore, native_fork_saved
    from beta_engine.infrastructure.db import native_fork_runtime_state as legacy

    assert legacy.component is native_fork_saved.component is native_fork_restore.component is pure.component
    assert legacy.commit_prepared is native_fork_draft.commit_prepared is pure.commit_prepared
    assert legacy.SAVED_SCHEMA == native_fork_saved.SAVED_SCHEMA == native_fork_restore.SAVED_SCHEMA == pure.SAVED_SCHEMA


def test_staged_fork_supporting_readers_are_available_without_orm():
    code = """
import sys

class NoPersistence:
    def find_spec(self, name, *_):
        if name.split(".")[0] == "sqlalchemy" or name.startswith(
            "beta_engine.infrastructure.db"
        ):
            raise AssertionError(name)

sys.meta_path.insert(0, NoPersistence())
from beta_engine.application.saved_initial_world_component import load_saved_initial_world
from beta_engine.domain.players.saved_calendar_match_evidence import (
    _parse_saved_calendar_match_evidence,
)
from beta_engine.domain.saved_run_prospect_source import load_saved_run_prospect_source

scope = {"run_id": "run", "branch_id": "branch"}
assert load_saved_initial_world({}, **scope) is None
assert _parse_saved_calendar_match_evidence({}, **scope) is None
assert load_saved_run_prospect_source({"content": {}}, run_id="run") is None
for reader, key, ownership in (
    (load_saved_initial_world, "initial_world", scope),
    (_parse_saved_calendar_match_evidence, "calendar_standalone_match", scope),
    (load_saved_run_prospect_source, "run_prospect_source", {"run_id": "run"}),
):
    try:
        reader({"content": {key: {"not": "an authenticated component"}}}, **ownership)
    except ValueError:
        pass
    else:
        raise AssertionError("malformed staged input accepted: " + key)
"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
