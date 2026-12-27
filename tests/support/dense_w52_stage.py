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
    STOPS, TWO_SEASON_STOPS, _check_choices, _check_publication, advance, open_dense,
)
from tests.support.gen2_native import NativeCareer
from tests.support.ordinary_campaign_stage import (
    _backup, _checkpoint_files, _read_manifest, _saved_root, _validate_results, _write_manifest,
)

SCHEMA = "synthetic_dense_checkpoint.v1"


def check_parent(record, source, planned, stop, *, stops=STOPS):
    if record.get("schema") != SCHEMA or record.get("source") != source:
        raise ValueError("Different dense W52 selection")
    week = record.get("week")
    if type(week) is not int or week not in stops or stop not in stops or week > stop:
        raise ValueError("Invalid dense W52 checkpoint week")
    if not record.get("saved_root") or not record.get("tour_fingerprint"):
        raise ValueError("Missing Saved evidence")
    _validate_results(record, sum(n for w, n in planned.items() if w < week))


def _restore(previous, dest, source, planned, stop, stops):
    manifest, database = _checkpoint_files(previous.absolute(), False)
    record = _read_manifest(manifest, False)
    check_parent(record, source, planned, stop, stops=stops)
    career = _backup(NativeCareer(database, record["opening"]), dest)
    _saved_root(career, record)
    return career, record


def _save(dest, source, career, saved, ids, decisions, stop):
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    record = dict(schema=SCHEMA, source=source, week=stop, opening=career.opening,
                  tour_fingerprint=saved["tour_fingerprint"], head=saved["saved_head_revision_id"],
                  matches=sorted(ids), decisions=dict(decisions), prior_entry=saved.get("prior_entry"),
                  root_replay=False)
    record["saved_root"] = _saved_root(career, record)
    _write_manifest(dest, "checkpoint.json", record)
    return record


def stage(dest, stop, previous=None, replay=False, *, two_seasons=False, reuse_worker=False):
    if not __debug__:
        raise RuntimeError("Enable assertions for the W52 checks")
    started = perf_counter()
    allowed = TWO_SEASON_STOPS if two_seasons else STOPS
    if type(stop) is not int or stop not in allowed[1:]:
        raise ValueError("Check the stage boundary and --two-seasons selection")
    early, request, population = campaign(two_seasons=two_seasons)
    planned = preflight(request)
    source = canonical_hash(request.model_dump(mode="json"))
    dest = dest.absolute()
    dest.mkdir(mode=0o700, exist_ok=False)
    if previous is None:
        career, saved, ids = open_dense(dest, early, request, population)
        first, decisions = 3, defaultdict(list)
    else:
        copying = perf_counter()
        career, parent = _restore(previous, dest, source, planned, stop, allowed)
        print(f"ATP_RESTORE first={parent['week']} elapsed_s={perf_counter()-copying:.6f}", flush=True)
        first, ids = parent["week"], set(parent["matches"])
        decisions = defaultdict(list, parent["decisions"])
        saved = dict(saved_head_revision_id=parent["head"], tour_fingerprint=parent["tour_fingerprint"],
                     prior_entry=parent.get("prior_entry"))
        _check_choices(request, decisions, first)
        _check_publication(career, request.editions, saved, first, ids)
    if stop > first:
        saved = advance(career, request, planned, saved, ids, decisions, first, stop, reuse_worker=reuse_worker)
    elif not replay:
        raise ValueError("A same-week copy requires Replay")
    record = _save(dest, source, career, saved, ids, decisions, stop)
    if replay:
        auditing = perf_counter()
        _replay_from_root(career, saved, timeout=14400)
        _saved_root(career, record)
        print(f"ATP_REPLAY stop={stop} elapsed_s={perf_counter()-auditing:.6f}", flush=True)
        _write_manifest(dest, "replay.json", dict(record, root_replay=True))
    print("Verified", stop, "matches", len(ids), "Replay", replay, "database bytes",
          career.database.stat().st_size, "seconds", round(perf_counter()-started, 2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--stop", type=int, choices=TWO_SEASON_STOPS[1:], required=True)
    parser.add_argument("--two-seasons", action="store_true", help="Select on every stage starting at creation")
    parser.add_argument("--reuse-worker", action="store_true", help="Pair eligible four-week segments within one stage")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    stage(args.destination, args.stop, args.previous, args.replay,
          two_seasons=args.two_seasons, reuse_worker=args.reuse_worker)
