"""A native opening root can be derived without importing its SQL stage."""

import subprocess
import sys


def test_fax_opening_projection_import_does_not_load_legacy_storage():
    result = subprocess.run(
        [sys.executable, "-c", """
import sys
from beta_engine.application.fax_native_opening_root import initial_root
assert callable(initial_root)
assert 'sqlalchemy' not in sys.modules
assert 'beta_engine.infrastructure.db.models' not in sys.modules
assert 'beta_engine.application.fax_opening_play' not in sys.modules
"""],
        check=False,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
