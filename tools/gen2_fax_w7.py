"""Authenticate a private W7 copy, replay the full history and reopen in a new process."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.internal import check_store
from beta_engine.experiment_gen2.l5audit import lineage, replay_audit
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from beta_engine.experiment_gen2.saved_draw import adoption_inputs, first_receipt
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


RUN = "run-a76f936d4f174e168683f4d3dc4c19dc"
BRANCH = "branch-13a9036558594c46944d73577a6da009"
SOURCE = "saved-revision-8efa3068db2f43d68b706e88845eef6f"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_saved(runtime, week):
    assert runtime.summary["facts"]["migrated_from"]["revision_id"] == SOURCE
    assert runtime.clock.weeks_per_year == 61
    assert (runtime.state.week.season_index, runtime.state.week.week) == (0, week)
    assert runtime.state.slot_cursor == 0 and not runtime.pending
    packages = load_saved_run_package_state(runtime.payload, run_id=RUN, branch_id=BRANCH)
    projection = CalendarPackageRunAdapter.project_calendar(packages, package_id="calendar-2000-2001")
    ids = [e.event_id for e in projection.calendar.events if e.event_id.startswith("FAX-ACCEPT-WT-")]
    assert sorted(ids) == [f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 81)]
    players = {p.player_id: p.model_dump(mode="json") for p in runtime.cp.players}
    assert len(players) == len(runtime.cp.players) >= 1_000
    return {
        "saved": runtime.head_id,
        "root": runtime.head_root,
        "tour": runtime.tour_fingerprint,
        "checkpoint": runtime.cp_fp,
        "players": len(players),
        "player_state": canonical_hash(players),
        "ranking": runtime.state.rankings[-1].fingerprint,
        "weeks_per_year": runtime.clock.weeks_per_year,
        "planned": len(ids),
    }


def record_lineage(store, report):
    assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert store.db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    chain = lineage(store, RUN, BRANCH)
    assert chain[0][0] == SOURCE
    report["head"], report["root"] = chain[-1]
    report["lineage"] = len(chain)
    actions = []
    for revision, root in chain:
        header = store.read_header(RUN, revision, root)
        actions.extend(store.get_json(digest)["command"]["action"] for digest in header["steps"])
    report["actions"] = sorted(set(actions))
    report["commands"] = len(actions)


def verify_open(runtime):
    facts = inspect_saved(runtime, 7)
    assert runtime.saved.competition_root.schema_version == "fax_sporting_root.v1"
    assert facts["player_state"] == "03d6e3299f58dd1e405ebbd0049ee4e14b7d0506d6fe33b3f7da07c01a4060e0"
    assert facts["root"] == "b038b5e6a8d8d101203af09f979aedd31dca2f3ce555e58a418eba8757d4b2ef"
    assert facts["tour"] == "77c0e0114275aa5339ab4e76489bd4d993f5683c3345fddc7ae55f7a95dece5f"
    assert facts["checkpoint"] == "fda1aa611a902410e97d3d67089e2fe3dd7a64c5168cc732390fad00c7c7b449"
    assert facts["ranking"] == "7289ef4bb4c2dd2e082e921d4097a9baf6398c75bbe588fea541c5003ac05099"
    assert runtime.recovery is None and not runtime.pending
    closed = first_receipt(runtime)
    assert runtime.execute(closed.request) == closed.result
    assert not runtime.pending
    ids = [f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 9)]
    assert all(runtime.history_edition(eid).result_confirmed for eid in ids)
    assert not adoption_inputs(runtime)
    blockers = runtime.transition_blockers(season=False)
    assert {"saved_draw_required:" + f"FAX-ACCEPT-WT-{i:03d}" for i in (9, 10)} <= set(blockers)
    facts["blocked"] = blockers
    results = runtime.ranking_results(runtime.state, runtime.cp, runtime.cp.week, runtime.clock)
    assert len({r.player_id for r in results if r.edition_id == ids[-1]}) == 52
    facts["opening_receipt"] = canonical_hash(closed.model_dump(mode="json"))
    return facts


def verify(database, resume):
    report = {}
    check_store(database, RUN, BRANCH)
    with closing(L5Store(database, run_id=RUN)) as store:
        record_lineage(store, report)
        assert report["commands"] == 54 and report["lineage"] == 22
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
            report["serial_result_bytes"] = runtime.reuse_result_bytes
            report["facts"] = verify_open(runtime)
        print("W7_OPEN", json.dumps(report), flush=True)
        if not resume:
            prior = dict(store.serial_encoding_stats)
            replay = replay_audit(store, RUN, BRANCH, from_anchor=False)
            assert replay["head"] == report["head"] and replay["steps"] == report["commands"]
            assert replay["revisions"] == report["lineage"] - 1
            if report["serial_result_bytes"]:
                # Count only replay. Migration already owns W1 and no match is replayed twice.
                usage = {
                    key: store.serial_encoding_stats.get(key, 0) - prior.get(key, 0)
                    for key in ("composed_slots", "reused_results")
                }
                assert usage["composed_slots"] > 0 and usage["reused_results"] > 0
                report["replay_encoding"] = usage
            report["replay"] = replay
            print("W7_REPLAY", json.dumps(replay), flush=True)
        assert store.branch_head(RUN, BRANCH) == (report["head"], report["root"])
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    directory = Path("fax-verification")
    database = directory / "seed.db"
    digest = sha(database)
    assert digest == "c4b251085ad4ef7f1122a7a9282cbcb941501e181037676784f542998d4bbfb3"
    started = time.monotonic()
    report = verify(database, args.resume)
    report["input"] = digest
    restart = directory / "restart.json"
    if not args.resume:
        subprocess.run([sys.executable, __file__, "--resume"], check=True, timeout=300)
        second = json.loads(restart.read_text())
        assert all(report[k] == second[k] for k in ("input", "head", "lineage", "commands", "facts"))
        report["process_restart"] = True
    assert sha(database) == digest
    report["seconds"] = round(time.monotonic() - started, 3)
    destination = restart if args.resume else directory / "verified.json"
    with destination.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
    print("W7_VERIFIED", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
