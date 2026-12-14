"""Run the codec matrix on a pair of disposable SQLite L5 saves."""
from contextlib import closing
from pathlib import Path
import tempfile
import sqlite3
import subprocess
import sys
import os

from tests.experiment_gen2 import test_phase6_checkpoint as live

with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as td:
    path = Path(td)
    db = live._native(path)
    with closing(sqlite3.connect(db)) as conn:
        head, root = live._pointer(conn)
    live.cli("create", db, path/"first", *live.OWNER, "--saved-head", head, "--root", root)
    live._capture_live(db, path/"second")
    subprocess.run([sys.executable, "-u", "-m", "tools.phase8_bench", path/"first/career.sqlite",
                    path/"second/career.sqlite", "--label", "small"], check=True)
    subprocess.run([sys.executable, "-u", "-m", "tools.phase8_payload", path/"first/career.sqlite",
                    path/"second/career.sqlite", "--label", "small"], check=True)
