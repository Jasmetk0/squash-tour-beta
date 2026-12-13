"""Adversarial controls independent of timed runs."""
import os
from pathlib import Path
import subprocess
import sys

env = dict(os.environ, GITHUB_EVENT_NAME="test_suite_preflight", PYTHONPATH="src:.", BETA_ENGINE_MATCH_WORKERS="0")
target = "tests/api/probe_private_seed.py"
source = Path(target)
assert not source.exists()
source.write_text('''
import pytest
import os
from pathlib import Path
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_calendar_tour_flow import inspect


def test_private_copy(prepared_slots_w52, prepared_slots, tmp_path):
    seed, view = prepared_slots_w52
    assert view["saved"] and len(view["players"]) == 8
    supplied = os.environ.get("GLOBAL_SLOT_PREPARED_DATABASE")
    if supplied:
        assert prepared_slots == Path(supplied) and seed != prepared_slots
        assert prepared_slots.read_bytes() == b"foreign"
    else:
        assert seed == prepared_slots
    path = tmp_path / "copy.db"
    copy_database(seed, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        assert inspect(server) == view
    path.write_bytes(b"broken private copy")
    assert seed.read_bytes() != path.read_bytes()
    if os.environ.get("BREAK_SEED"):
        with seed.open("ab") as stream:
            stream.write(b"bad")
''')
marker = Path(os.environ["RUNNER_TEMP"]) / "foreign.sqlite"
marker.write_bytes(b"foreign")


def run(test, *, expect=None, variables=None):
    child = subprocess.run([sys.executable, "-m", "pytest", "-o", "addopts=", "--maxfail=1", "-v",
                            "--durations=8", test], env={**env, **(variables or {})},
                           capture_output=True, text=True)
    print(child.stdout[-3400:], child.stderr[-600:], flush=True)
    if expect is None:
        assert child.returncode == 0
    else:
        assert child.returncode == 1 and expect in child.stdout
        print("EXPECTED_FAILURE", expect, flush=True)


try:
    run(target, variables={"GLOBAL_SLOT_PREPARED_DATABASE": str(marker), "GLOBAL_SLOT_CALENDAR": "80"})
    assert marker.read_bytes() == b"foreign"
    run(target, variables={"BREAK_SEED": "1"}, expect="A consumer modified the W52 global-slot seed")
finally:
    source.unlink()

engine = Path("src/beta_engine/experiment_gen2/runtime_l5.py")
original = engine.read_text()
stale = "if tail != (len(self.pending), self.head_root, self.draft_link):"
assert original.count(stale) == 1
try:
    engine.write_text(original.replace(stale, "if tail is None:"))
    run("tests/api/test_gen2_internal.py::test_internal_gen2_migration_play_replay_and_gen1_fallback",
        expect="A stale writer must not erase the competing journal")
finally:
    engine.write_text(original)
