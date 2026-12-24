"""A package-only Saved Draw must not open the stock persistence adapter."""

import subprocess
import sys

import pytest

from beta_engine.application.saved_fax_knockout_feeders import (
    _read_physical_draw_component,
)

_SCOPE = {"run_id": "r", "branch_id": "b"}
_COMPONENT = "simulation_slot_match_state"


def test_package_draw_reader_imports_without_stock_persistence():
    program = """
import sys

class RejectStock:
    def find_spec(self, name, *_):
        if name.startswith(('sqlalchemy', 'beta_engine.infrastructure.db')):
            raise AssertionError(name)

sys.meta_path.insert(0, RejectStock())
from beta_engine.application.saved_fax_knockout_feeders import _read_physical_draw_component
assert _read_physical_draw_component({'content': {}}, run_id='r', branch_id='b') == {}
"""
    subprocess.run([sys.executable, "-c", program], check=True, timeout=30)


@pytest.mark.parametrize("component", [{}, [], False])
def test_present_malformed_physical_projection_still_fails_closed(component):
    with pytest.raises((TypeError, ValueError)):
        _read_physical_draw_component({"content": {_COMPONENT: component}}, **_SCOPE)
