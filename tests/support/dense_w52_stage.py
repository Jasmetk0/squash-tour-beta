"""Resume a dense W52 diagnostic on a fresh SQLite backup. Input is a trusted private test directory."""
import argparse
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from time import perf_counter

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_ordinary_template_best_n import _replay_from_root
from tests.support.dense_w52 import campaign, preflight
from tests.support.dense_w52_play import (
    STOPS, _check_choices, _check_publication, _require_boundary, advance, open_dense,
)
from tests.support.gen2_native import NativeCareer
from tests.support.ordinary_campaign_stage import (
    _backup, _checkpoint_files, _read_manifest, _saved_root, _validate_results, _write_manifest,
)

SCHEMA = "synthetic_dense_checkpoint.v1"


def check_parent(record, source, planned, stop):
    if record.get("schema") != SCHEMA or record.get("source") != source:
        raise ValueError("Different dense W52 selection")
    week = record.get("week")
    _require_boundary(week)
    _require_boundary(stop)
    if week > stop:
        raise ValueError("Invalid dense W52 checkpoint week")
    if not record.get("saved_root") or not record.get("tour_fingerprint"):
        raise ValueError("Missing Saved evidence")
    _validate_results(record, sum(n for w, n in planned.items() if w < week))


def _require_progress(first, stop, replay):
    if first == stop and not replay:
        raise ValueError("A same-week copy requires Replay")


def _read_parent(previous, request, source, planned, stop, replay):
    manifest, database = _checkpoint_files(previous.absolute(), False)
    record = _read_manifest(manifest, False)
    check_parent(record, source, planned, stop)
    _require_progress(record["week"], stop, replay)
    if record.get("root_replay") is not False or not record.get("head"):
        raise ValueError("Missing pre-Replay Tour evidence")
    _check_choices(request, record.get("decisions"), record["week"])
    return NativeCareer(database, record["opening"]), record


def _checkpoint(source, career, saved, ids, decisions, stop, planned):
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    record = dict(schema=SCHEMA, source=source, week=stop, opening=career.opening,
                  tour_fingerprint=saved["tour_fingerprint"], head=saved["saved_head_revision_id"],
                  matches=sorted(ids), decisions=dict(decisions), prior_entry=saved.get("prior_entry"),
                  root_replay=False)
    record["saved_root"] = _saved_root(career, record)
    check_parent(record, source, planned, stop)
    return record


def _resume(dest, previous, request, source, planned, stop, replay):
    original, parent = _read_parent(previous, request, source, planned, stop, replay)
    dest.mkdir(mode=0o700, exist_ok=False)
    career = _backup(original, dest)
    _saved_root(career, parent)
    first, ids = parent["week"], set(parent["matches"])
    saved = dict(saved_head_revision_id=parent["head"], tour_fingerprint=parent["tour_fingerprint"],
                 prior_entry=parent.get("prior_entry"))
    _check_publication(career, request.editions, saved, first, ids)
    return career, saved, ids, defaultdict(list, parent["decisions"]), first


def stage(dest, stop, previous=None, replay=False):
    if not __debug__:
        raise RuntimeError("Enable assertions for the W52 checks")
    _require_boundary(stop)
    if previous is None:
        _require_progress(STOPS[0], stop, replay)
    started = perf_counter()
    early, request, population = campaign()
    planned = preflight(request)
    source = canonical_hash(request.model_dump(mode="json"))
    dest = dest.absolute()
    if previous is None:
        dest.mkdir(mode=0o700, exist_ok=False)
        career, saved, ids = open_dense(dest, early, request, population)
        first, decisions = STOPS[0], defaultdict(list)
    else:
        career, saved, ids, decisions, first = _resume(dest, previous, request, source, planned, stop, replay)
    if stop > first:
        saved = advance(career, request, planned, saved, ids, decisions, first, stop)
    record = _checkpoint(source, career, saved, ids, decisions, stop, planned)
    _write_manifest(dest, "checkpoint.json", record)
    if replay:
        _replay_from_root(career, saved, timeout=14400)
        _saved_root(career, record)
        _write_manifest(dest, "replay.json", dict(record, root_replay=True))
    print("Verified", stop, "matches", len(ids), "Replay", replay, "database bytes",
          career.database.stat().st_size, "seconds", round(perf_counter()-started, 2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--stop", type=int, choices=STOPS[1:], required=True)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    stage(args.destination, args.stop, args.previous, args.replay)
