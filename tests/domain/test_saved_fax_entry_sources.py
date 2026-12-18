import subprocess
import sys


def test_saved_fax_entry_sources_do_not_import_live_database():
    code = """
import sys
from beta_engine.domain.tournaments.saved_application_validation_slots import load_saved_application_validation_slots
from beta_engine.domain.tournaments.saved_run_entry_decision_slots import load_saved_run_entry_decision_slots
from beta_engine.domain.tournaments.saved_tournament_application_submissions import load_saved_application_submissions
for load in (load_saved_application_validation_slots, load_saved_run_entry_decision_slots,
             load_saved_application_submissions):
    assert load({"content": {}}, run_id="run", branch_id="branch") is None
assert "beta_engine.infrastructure.db.models" not in sys.modules
assert "sqlalchemy" not in sys.modules
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)
