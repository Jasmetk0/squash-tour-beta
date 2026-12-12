"""Inventory the immutable 001–004 W4 artifact. Never install a schedule or update a Run."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from beta_engine.application.fax_opening_review import (
    CALENDAR, CalendarPackageRunAdapter, review_evidence, historical_professionals,
    participation_index, fax_reference_entry_capacity,
)
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.run_revisions import saved_revision_content_hash
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming, resolve_entry_timing
from beta_engine.domain.tournaments.prestart_entry import PUBLICATION, OfficialPublication
from beta_engine.domain.prestart_history import historical_records
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.saved_v2_store import read_payload

run_id = "run-02596d56161c458fa248c2c1629dbf95"
branch_id = "branch-28cd05f062fd4f3f91eba9a9d4e810dd"
head = "saved-revision-4aa8287322014cf18dafbfca09753a26"
scope = dict(run_id=run_id, branch_id=branch_id)
root_dir = Path(sys.argv[1]).resolve()
files = sorted({file.resolve() for file in root_dir.rglob("pair.db") if file.is_file()})
print("Artifact inventory", [(str(p.relative_to(root_dir)), p.stat().st_size) for p in files], flush=True)

def at_head(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        conn.execute("PRAGMA query_only=ON")
        sql = "SELECT revision_id FROM branch_saved_revisions WHERE run_id=? AND branch_id=? ORDER BY sequence DESC LIMIT 1"
        return conn.execute(sql, (run_id, branch_id)).fetchone() == (head,)

copies = [p for p in files if at_head(p)]
assert copies, "No physical artifact at the expected immutable revision"
db = copies[0]

def sha(path=db):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


from collections import Counter
import os, shutil, threading, time, resource
from tests.api.test_fax_native_opening import _restart
from beta_engine.application.calendar_tour_service import CalendarTourService

before = sha()
expected = "3993336720131542cf62b7fd34440d7bee20f2422b71504bb679f92e85add0f4"
assert before == expected and db.stat().st_size == 2127200256
path = Path(os.environ["RUNNER_TEMP"]) / "benchmark_w4"
path.mkdir()
for name in ("fax-test-points-v1.json", "pair.db"):
    if (db.parent / name).is_file():
        shutil.copyfile(db.parent / name, path / name)
if (db.parent / "world-packages").is_dir():
    shutil.copytree(db.parent / "world-packages", path / "world-packages")
target = path / "pair.db"
assert sha(target) == before
print("W4 immutable source and input copy", before, flush=True)
thread = threading.get_ident()
stop = threading.Event()
leaves, inclusive, callers = Counter(), Counter(), Counter()

def sample():
    last = time.perf_counter()
    while not stop.wait(0.012):
        now = time.perf_counter()
        delta = now - last
        last = now
        frame = sys._current_frames()[thread]
        stack = []
        while frame is not None:
            code = frame.f_code
            if "/beta_engine/" in code.co_filename:
                stack.append((code.co_filename.rsplit("/", 1)[-1], code.co_name, frame.f_lineno))
            frame = frame.f_back
        if not stack:
            continue
        file, name, line = stack[0]
        leaves[f"{file}:{line} {name}"] += delta
        for key in {f"{x}:{y}" for x,y,_ in stack}:
            inclusive[key] += delta
        callers[" / ".join(f"{x}:{z}" for x,y,z in stack[:4])] += delta

with _restart(path) as server:
    repository = server.app.state.runtime.repository
    watcher = threading.Thread(target=sample, daemon=True)
    wall, cpu = time.perf_counter(), time.process_time()
    watcher.start()
    try:
        view = CalendarTourService(repository).inspect(**scope)
        print("INSPECT", round(time.perf_counter()-wall,3), round(time.process_time()-cpu,3),
              "KiB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              view["saved_head_revision_id"], view["tour_fingerprint"], flush=True)
        assert view["saved"] and view["saved_head_revision_id"] == head
    finally:
        stop.set()
        watcher.join()
        for label, series in [("SELF",leaves),("STACK",callers),("TOTAL",inclusive)]:
            for name, value in series.most_common(45):
                print(label, round(value,2), name, flush=True)
assert sha()==before
print("Original unchanged", sha(), "service copy after app close", sha(target))
