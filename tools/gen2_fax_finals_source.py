"""Identify the actual Calendar stored on the v5 Branch before attempting Finals."""

from contextlib import closing
import json
import sqlite3

from beta_engine.application.fax_opening_history import CALENDAR
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.saved_v2_store import read_payload
from tools.gen2_fax_w2 import sha, source_identity

SEED = "da7f46973544fa257e1fcbc4b4fa5207c1669ddcccce30053cae6bc225e6ba1c"
REGULAR = tuple(f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 80))
LAST = "FAX-ACCEPT-WT-080"
FINALS = "FAX-ACCEPT-WT-FINALS"


def calendar_tail(packages):
    """Match the whole season, not just the suffix of one Edition ID."""
    entries = [
        entity for entity in packages.entities
        if entity.source_package_id == CALENDAR and entity.source_entity_id.startswith("FAX-ACCEPT-WT-")
    ]
    actual = {entity.source_entity_id for entity in entries}
    if len(entries) != 80 or actual != {*REGULAR, LAST}:
        raise ValueError("Expected the original 80-Edition v5 test Calendar")
    entity, = [e for e in entries if e.source_entity_id == LAST]
    event = SeasonCalendarEvent.model_validate(entity.payload)
    if event.event_id != LAST or event.season != "2000/2001" or event.season_week != 61:
        raise ValueError("Foreign closing Edition")
    if event.category != "PLATINUM" or not event.qualification_draw_size:
        raise ValueError("Expected a regular Platinum Edition with Qualification")
    return {
        "packages": packages.fingerprint, "source": entity.content_fingerprint,
        "id": event.event_id, "category": event.category, "week": event.season_week,
        "main": event.main_draw_size, "qualification": event.qualification_draw_size,
        "overrides": event.event_level_overrides, "has_finals": FINALS in actual,
    }


def seed_calendar(seed):
    if sha(seed) != SEED:
        raise ValueError("Expected the pinned native v5 pair.db")
    run, branch, head, _ = source_identity(seed, "v5")
    with closing(sqlite3.connect(seed.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        raw, = db.execute(
            "SELECT payload_json FROM branch_saved_revisions "
            "WHERE run_id=? AND branch_id=? AND revision_id=?", (run, branch, head),
        ).fetchone()
        payload = json.loads(read_payload(db, run, raw))
    packages = load_saved_run_package_state(payload, run_id=run, branch_id=branch)
    details = calendar_tail(packages)
    print("V5_SAVED_CALENDAR", json.dumps(details), flush=True)
    return run, branch, head, details
