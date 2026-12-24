import subprocess
import sys

from beta_engine.domain.saved_run_prospect_source import load_saved_run_prospect_source


def test_saved_source_decoder_imports_no_legacy_database():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from beta_engine.domain.saved_run_prospect_source import load_saved_run_prospect_source
assert load_saved_run_prospect_source({"content": {}}, run_id="run") is None
assert "beta_engine.infrastructure.db.models" not in sys.modules
assert "sqlalchemy" not in sys.modules
""",
        ],
        check=True,
        timeout=30,
    )


def test_legacy_prospect_source_decoder_is_the_same_function():
    from beta_engine.infrastructure.db.run_prospect_source_state import (
        load_saved_run_prospect_source as legacy_load,
    )

    assert legacy_load is load_saved_run_prospect_source
