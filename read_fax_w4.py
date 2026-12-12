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

def read():
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        conn.execute("PRAGMA query_only=ON")
        sql = ("SELECT revision_id, run_id, branch_id, sequence, parent_revision_id, kind, "
               "payload_schema_version, content_hash, payload_json, change_summary_json "
               "FROM branch_saved_revisions WHERE run_id=? AND branch_id=? ORDER BY sequence DESC LIMIT 1")
        cursor = conn.execute(sql, (run_id, branch_id))
        row = dict(zip([x[0] for x in cursor.description], cursor.fetchone(), strict=True))
        assert row["revision_id"] == head
        print("W4 source", head, row["sequence"], row["content_hash"], flush=True)
        expected = row.pop("content_hash")
        row["payload"] = json.loads(read_payload(conn, run_id, row.pop("payload_json")))
        row["change_summary"] = json.loads(row.pop("change_summary_json"))
        assert saved_revision_content_hash(**row) == expected
        assert conn.total_changes == 0
        return row["payload"]

before = sha()
assert all(sha(p) == before for p in copies[1:]), "Ambiguous database images for the expected head"
payload = read()
packages = load_saved_run_package_state(payload, **scope)
lifecycles = load_saved_lifecycle(payload, **scope)
root = lifecycles[0]
assert [s.week.week for s in lifecycles] == [1, 2, 3, 4]
clock = root.week.calendar
calendar = CalendarPackageRunAdapter.project_calendar(packages, package_id=CALENDAR).calendar
from beta_engine.application.fax_reference_entry_schedule import plan_regular_entries, operations_due
dates_005 = plan_regular_entries(calendar.events, clock)
assert len(dates_005) == 75
print("W1 HANDOFF", operations_due(dates_005, entry_position(clock, 0)), flush=True)
print("W4 HANDOFF", operations_due(dates_005, entry_position(clock, 3)), flush=True)
actions = participation_index(packages)
pros = historical_professionals(packages)
pubs = sorted(p.effective.year_week for p in historical_records(packages, PUBLICATION, OfficialPublication))
print("Verified publications", pubs, "Calendar", len(calendar.events), "weeks", clock.weeks_per_year)
assert pubs == [31, 32, 33] and len(calendar.events) == 80
for event in sorted(calendar.events, key=lambda e:e.event_id):
    w = event.start_season_week
    if w < 4 or w > 10:
        continue
    ent, = [e for e in packages.entities if e.source_package_id == CALENDAR and e.source_entity_id == event.event_id]
    play = entry_position(clock, w - 1)
    report = review_evidence(packages, ent, play, root, fax_reference_entry_capacity(event), actions.values(), pros)
    print("SAVED", event.category, json.dumps(report, sort_keys=True), flush=True)
    # A proposal only. Compare the same offsets as 003/004 to the actual timing validator.
    def label(pos):
        return "YW" + str(pos.year_week) if pos.ordinal < 0 else "W" + str(pos.week)
    def at(offset):
        return entry_position(clock, play.ordinal - offset)
    print("PROPOSAL ONLY", event.event_id, "notice,main,close/publication,Q,draw,play",
          [label(at(n)) for n in (8, 7, 6, 5, 1, 0)], flush=True)
    if at(7).ordinal >= 0 or at(8).ordinal >= 0:
        continue
    timing = PrestartEntryTiming(schema_version="prestart_entry_timing.v1",
        announcement=at(8), main_open=at(7), draw=at(1))
    try:
        dates = resolve_entry_timing(timing, play)
    except ValueError as exc:
        print("TIMING REJECTED", event.event_id, str(exc), flush=True)
        assert at(6).ordinal >= 0
    else:
        assert dates["ranking_publication_week"] == at(6)
        assert dates["qualification_open"] == at(5)
        print("TIMING ONLY", event.event_id, "Q before Run", at(5).ordinal < 0)
assert before == sha()
print("UNCHANGED", before, flush=True)
