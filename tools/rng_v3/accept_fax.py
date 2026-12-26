"""Read-only acceptance of a locally generated v3 FAX v0.3 database."""

import argparse
from contextlib import closing
import gc
import json
from pathlib import Path

from tools import bench_fax_v03_full_season as fax


def _check_profile(rt):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2 import native_creation

    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    document = fax.build_fax_v03_portfolio_document(
        fax.load_fax_v03_design(), clock, target_season_index=1, chronological_closure=False)
    pilot = native_creation._read_edition_document(document.entities, clock, document.explicit_scope)
    fax._check_frozen_configuration(rt, pilot=pilot, clock=clock, players=1040, seed=2030001)
    if rt.world.weekly_rng != "sport-rng.v3" or rt.world.numerics != "sport-math.v3.candidate.1":
        raise ValueError("Wrong sporting contract for FAX acceptance")
    if rt.summary["facts"]["native_creation"]["command"].get("cohort_target") is not None:
        raise ValueError("Use the reference opening without optional additional cohorts")


def _complete(week, counts, finals, ranking):
    if week != (1, 61) or ranking is None:
        raise ValueError("Expected season 1 W61 with published ranking")
    drawn, confirmed, matches = counts
    if (drawn, confirmed) != (75, 75) or matches <= 0:
        raise ValueError("Incomplete ordinary FAX portfolio")
    _check_finals(finals)


def _check_finals(finals):
    if not finals or not finals["confirmed"]:
        raise ValueError("Finals not confirmed")
    if not finals["champion_player_id"]:
        raise ValueError("Finals champion missing")
    ids = finals["played_match_ids"]
    topology = (finals["group_match_count"], finals["knockout_match_count"])
    if (len(ids), len(set(ids)), topology) != (15, 15, (12, 3)):
        raise ValueError("Incomplete Finals matches")


def _inspect(rt, prefix):
    _check_profile(rt)
    week = rt.state.week
    position = (week.season_index, week.week)
    ranking = rt.ranking_at(week.ordinal)
    finals = fax._saved_finals_summary(rt)
    counts = fax._saved_ordinary_counts(rt, finals)
    if not prefix:
        _complete(position, counts, finals, ranking)
    return dict(scope="prefix-only" if prefix else "one-reference-season",
                week=position, head=rt.head_id, root=rt.head_root,
                ordinary=counts, finals=finals, ranking=ranking.fingerprint if ranking else None)


def _replay(store, run, branch, expected_head):
    from beta_engine.experiment_gen2.l5audit import replay_audit

    audit = replay_audit(store, run, branch, from_anchor=False)
    if audit["anchor"] != "not-used" or audit["head"] != expected_head:
        raise ValueError("Full root Replay did not reach the inspected head")
    return audit


def _check_unchanged(store, version, owner, report):
    store.assert_same_file()
    if store.db.execute("PRAGMA data_version").fetchone() != version:
        raise ValueError("Database changed during acceptance")
    if tuple(store.branch_head(*owner)) != (report["head"], report["root"]):
        raise ValueError("Saved head changed during acceptance")
    if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")


def accept(database, prefix=False):
    database = database.absolute()
    owners = fax._resume_metadata(database)
    if not owners:
        raise ValueError("Expected the retained benchmark database and metadata")
    run, branch = owners["run_id"], owners["branch_id"]
    fax.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    stat = database.stat()
    with closing(L5Store.inspection_reader(str(database), run, (stat.st_dev, stat.st_ino))) as store:
        version = store.db.execute("PRAGMA data_version").fetchone()
        with closing(L5Runtime.open(store, run, branch)) as rt:
            report = _inspect(rt, prefix)
        del rt
        gc.collect()
        audit = _replay(store, run, branch, report["head"])
        _check_unchanged(store, version, (run, branch), report)
    return dict(**report, audit=audit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--prefix", action="store_true", help="Diagnostic only. Cannot attest a season.")
    args = parser.parse_args()
    print(json.dumps(accept(args.db, args.prefix), sort_keys=True))
