import subprocess
import sys

import pytest

from beta_engine.domain.run_packages import RunPackageState
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)


def test_native_decoder_does_not_import_legacy_orm():
    code = """
import sys
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
assert load_saved_run_package_state({}, run_id="run", branch_id="branch") is None
assert "beta_engine.infrastructure.db.models" not in sys.modules
assert "sqlalchemy" not in sys.modules
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)


def test_native_and_legacy_decode_the_same_strict_component():
    from beta_engine.infrastructure.db.run_package_state import (
        load_saved_run_package_state as legacy_load,
    )

    assert legacy_load is load_saved_run_package_state
    state = RunPackageState(run_id="run", branch_id="branch")
    component = {"fingerprint": state.fingerprint, "state": state.model_dump(mode="json")}
    payload = {"content": {RUN_PACKAGE_COMPONENT_KEY: component}}
    assert load_saved_run_package_state(payload, run_id="run", branch_id="branch") == state
    with pytest.raises(ValueError, match="identity or fingerprint"):
        load_saved_run_package_state(payload, run_id="run", branch_id="other")
    component["fingerprint"] = "0" * 64
    with pytest.raises(ValueError, match="identity or fingerprint"):
        load_saved_run_package_state(payload, run_id="run", branch_id="branch")
    component["unknown"] = None
    with pytest.raises(ValueError, match="Invalid Saved Revision"):
        load_saved_run_package_state(payload, run_id="run", branch_id="branch")
