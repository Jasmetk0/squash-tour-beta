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

from fastapi.encoders import jsonable_encoder
from probe_canonical import trace, counts, cpu_cost
from beta_engine.domain.replay_scope import active_memo
mode=os.environ['MODE']
with _restart(path) as server:
    repository = server.app.state.runtime.repository
    assert active_memo() is None
    wall, cpu = time.perf_counter(), time.process_time()
    view = CalendarTourService(repository).inspect(**scope)
    elapsed, cost = time.perf_counter()-wall, time.process_time()-cpu
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    assert active_memo() is None
    assert view["saved"] and view["saved_head_revision_id"] == head
    assert view["tour_fingerprint"] == "1355b1574deff90079bfff14d238e194653b09cf0b75b2f6d1b9aff7bc61e46c"
    print("COLD",mode, round(elapsed,3), round(cost,3),rss,head,view["tour_fingerprint"],flush=True)
    print("REUSE",mode,counts,cpu_cost,flush=True)
    body = json.dumps(jsonable_encoder(view), sort_keys=True, ensure_ascii=False, separators=(",", ":" )).encode()
    review = [hashlib.sha256(body).hexdigest(),len(body),trace.hexdigest()]
    print("EVIDENCE",mode,review,flush=True)
    proof = path.parent / 'w4_reference.json'
    if proof.exists():
        assert json.loads(proof.read_text()) == review
    else:
        assert mode == "A"
        proof.write_text(json.dumps(review))
assert sha()==sha(target)==before
print("SQLite unchanged",before,flush=True)
shutil.rmtree(path)
