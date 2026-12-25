"""One isolated checkpoint of the existing two-season synthetic campaign per invocation."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from time import perf_counter

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_best_n import _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_large_campaign import (
    _before_rollover, _campaign, _check_publication, _create,
)
from tests.support.gen2_native import NativeCareer
from tests.support.ordinary_template_season_runner import _planned_slot_counts

# Half-open linear weeks. W1 only freezes the calendar for the short probe.
STOPS = (1, 2, 26, 53, 78, 105)


def preflight(request):
    document = compile_native_template_package(request)
    portfolio = _read_edition_document(document.entities, request.calendar, document.explicit_scope)
    specs = portfolio.editions
    slots = _planned_slot_counts(specs, ())
    fields = [s for s in specs if s.shape.main_entrants == 128]
    assert len(specs) == 10 and len(fields) == 8
    for season in (0, 1):
        assert sum(s.week.season_index == season for s in fields) == 4
    assert all(s.first_play.season_index == s.week.season_index for s in specs)
    early, = [s for s in fields if s.first_play.ordinal == 55]
    dates = early.dates()
    assert dates["main_open"].ordinal == 50 and dates["ranking_publication_week"].ordinal == 51
    counts = [sum(n for w in slots if a <= w < b for _, n in slots[w])
              for a, b in zip(STOPS, STOPS[1:])]
    assert counts == [0, 487, 478, 487, 534]
    assert sum(counts) == sum(s.shape.population - 1 for s in specs) == 1986
    return {"source": document.source_fingerprint, "matches": counts, "early": early.edition_id}


def _checked_index(record, plan):
    if type(record.get("week")) is not int or record["week"] not in STOPS:
        raise ValueError("Unknown checkpoint boundary")
    index = STOPS.index(record["week"])
    if record["source"] != plan["source"] or not 0 < index < len(STOPS)-1:
        raise ValueError("Wrong campaign or no further segment")
    matches = record["matches"]
    if (not isinstance(matches, list) or not all(isinstance(mid, str) and mid for mid in matches)
            or len(matches) != len(set(matches)) or len(matches) != sum(plan["matches"][:index])):
        raise ValueError("Checkpoint match history differs from the plan")
    if record["week"] >= 53 and not record.get("prior_entry"):
        raise ValueError("Missing prior-season Entry evidence")
    return index


def _saved_root(career, record):
    with closing(L5Store(str(career.database), run_id=career.run)) as store:
        revision, root = store.branch_head(career.run, career.source)
        if revision != record["head"] or ("saved_root" in record and root != record["saved_root"]):
            raise ValueError("Checkpoint does not match the Saved head")
        store.read_header(career.run, revision, root)
        if store.db.execute("SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (career.source,)).fetchone():
            raise ValueError("Checkpoint has pending commands")
        return root


def _copy_checkpoint(previous, dest, plan):
    manifest, database = previous / "checkpoint.json", previous / "career.sqlite"
    if (previous.resolve() != previous.absolute() or not manifest.is_file() or not database.is_file()
            or any(p.is_symlink() for p in (manifest, database, *(previous / ("career.sqlite"+s)
                                                                for s in ("-wal", "-shm", "-journal"))))):
        raise ValueError("Use a private checkpoint directory with regular files")
    record = json.loads(manifest.read_text(encoding="utf-8"))
    checksum = record.pop("manifest_sha256", None)
    if "saved_root" in record or checksum is not None:
        if not record.get("saved_root") or canonical_hash(record) != checksum:
            raise ValueError("Checkpoint manifest changed")
    index = _checked_index(record, plan)
    source = NativeCareer(database, record["opening"])
    with closing(source.sqlite()) as db, closing(sqlite3.connect(dest / "career.sqlite")) as target:
        db.backup(target)
    copied = NativeCareer(dest / "career.sqlite", source.opening)
    _saved_root(copied, record)
    return copied, record, index


def _check_boundary(career, request, receipt, record):
    week = record["week"]
    if week in (53, 105):
        items = [i for i in request.editions if i.source.schedule.main[-1].week.ordinal < week-1]
        _check_publication(career, items, receipt, set(record["matches"]), week-1)
    else:
        with career.serve(startup_timeout=120) as tour:
            cold = tour.view()
        assert cold["saved_head_revision_id"] == record["head"]
        assert cold["tour_fingerprint"] == receipt["tour_fingerprint"]
    if week == 105:
        _replay_from_root(career, receipt, timeout=3600)


def advance(dest, previous=None):
    if not __debug__:
        raise RuntimeError("The campaign needs active verification assertions")
    started = perf_counter()
    request = _campaign()
    plan = preflight(request)
    dest = dest.absolute()
    dest.mkdir(mode=0o700, exist_ok=False)
    if previous is None:
        career = _create(dest, request, players=592)
        record = {"source": plan["source"], "opening": career.opening, "head": career.root,
                  "week": 1, "matches": []}
        index = 0
    else:
        career, record, index = _copy_checkpoint(previous.absolute(), dest, plan)
    end = STOPS[index+1]
    result = _play_segment(career, request, record["week"], end, record["head"])
    ids = result["matches"]
    assert len(ids) == len(set(ids)) == plan["matches"][index]
    assert set(ids).isdisjoint(record["matches"])
    if end == 53:
        record["prior_entry"] = _before_rollover(result, plan["early"])
    if end == 78:
        assert result["draw_rankings"][plan["early"]] == record["prior_entry"]
    record.update(week=end, head=result["saved_head_revision_id"], matches=record["matches"] + ids)
    _check_boundary(career, request, result, record)
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    record["saved_root"] = _saved_root(career, record)
    record["elapsed_seconds"] = perf_counter()-started
    record["database_bytes"] = career.database.stat().st_size
    record["manifest_sha256"] = canonical_hash(record)
    draft = dest / "checkpoint.pending"
    draft.write_text(json.dumps(record, sort_keys=True), encoding="utf-8")
    draft.rename(dest / "checkpoint.json")
    return {"week": end, "matches": len(record["matches"]), "head": record["head"],
            "root_replay": end == 105, "seconds": record["elapsed_seconds"],
            "database_bytes": record["database_bytes"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    print(json.dumps(advance(args.destination, args.previous)))
