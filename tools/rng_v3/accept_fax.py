"""Read-only acceptance of a locally generated v3 FAX v0.3 database."""

import argparse
from contextlib import closing
import gc
import json
import os
from pathlib import Path

from tools import bench_fax_v03_full_season as fax


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _check_profile(rt, rollover):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2 import native_creation

    clock = RunCalendar.fax_default(start_year=2030, season_count=3 if rollover else 2)
    document = fax.build_fax_v03_portfolio_document(
        fax.load_fax_v03_design(), clock, target_season_index=1, chronological_closure=False)
    pilot = native_creation._read_edition_document(document.entities, clock, document.explicit_scope)
    fax._check_frozen_configuration(rt, pilot=pilot, clock=clock, players=1040, seed=2030001)
    policy = (rt.world.weekly_rng, rt.world.numerics)
    _require(policy == ("sport-rng.v3", "sport-math.v3.candidate.1"), "Wrong sporting contract for FAX acceptance")
    command = rt.summary["facts"]["native_creation"]["command"]
    _require(command.get("cohort_target") is None, "Use the reference opening without optional additional cohorts")


def _check_publication(week, ranking, *, rollover=False):
    expected = (2, 1) if rollover else (1, 61)
    _require(week == expected, f"Expected season and week {expected}")
    _require(ranking is not None, "Missing published ranking")


def _check_results(counts, finals):
    drawn, confirmed, matches = counts
    _require((drawn, confirmed) == (75, 75), "Incomplete ordinary FAX portfolio")
    _require(matches > 0, "No ordinary matches")
    _check_finals(finals)


def _check_finals(finals):
    _require(finals, "Finals missing")
    _require(finals["participant_count"] == 8, "Unexpected Finals field")
    _require(finals["confirmed"], "Finals not confirmed")
    _require(finals["champion_player_id"], "Finals champion missing")
    ids = finals["played_match_ids"]
    topology = (finals["group_match_count"], finals["knockout_match_count"])
    _require(topology == (12, 3), "Unexpected Finals format")
    _require(len(ids) == 15, "Incomplete Finals matches")
    _require(len(set(ids)) == 15, "Duplicate Finals match IDs")


def _inspect(rt, prefix, rollover):
    _check_profile(rt, rollover)
    week = rt.state.week
    position = (week.season_index, week.week)
    both = rollover and not prefix
    ordinals = (week.ordinal - 1, week.ordinal) if both else (week.ordinal,)
    rankings = rt.rankings_at(ordinals)
    ranking = rankings.get(week.ordinal)
    closing_rank = rankings.get(week.ordinal - 1) if both else None
    finals = fax._saved_finals_summary(rt)
    counts = fax._saved_ordinary_counts(rt, finals)
    scope = "one-reference-season-and-rollover" if rollover else "one-reference-season"
    report = dict(scope="prefix-only" if prefix else scope,
                week=position, head=rt.head_id, root=rt.head_root,
                portfolio_fingerprint=rt.native_qmain.fingerprint,
                closing_ranking=closing_rank.fingerprint if closing_rank else None,
                ordinary=counts, finals=finals, ranking=ranking.fingerprint if ranking else None)
    if not prefix:
        _check_full_run(report, rollover)
    return report


def _check_full_run(report, rollover):
    _check_publication(report["week"], report["ranking"], rollover=rollover)
    _check_results(report["ordinary"], report["finals"])
    if rollover:
        _require(report["closing_ranking"] is not None, "Missing S1 closing ranking")


def _replay(store, run, branch, expected_head):
    from beta_engine.experiment_gen2.l5audit import replay_audit

    audit = replay_audit(store, run, branch, from_anchor=False)
    _require(audit["anchor"] == "not-used", "Replay used an anchor")
    _require(audit["head"] == expected_head, "Full root Replay did not reach the inspected head")
    return audit


def _check_unchanged(store, version, owner, report):
    store.assert_same_file()
    current = store.db.execute("PRAGMA data_version").fetchone()
    _require(current == version, "Database changed during acceptance")
    _require(tuple(store.branch_head(*owner)) == (report["head"], report["root"]), "Saved head changed during acceptance")
    _require(store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity check failed")


def _configure_inspection():
    from beta_engine.experiment_gen2 import performance_profile

    # As in the internal audit command, discard inherited profile defaults only.
    performance_profile.leave_out(os.environ)
    fax.configure_internal_runtime()


def _inspect_saved(store, owner, mode, reports):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Runtime.open(store, *owner)) as rt:
        report = _inspect(rt, *mode)
        if reports is not None:
            from tools.rng_v3.fax_reports import check_reports

            report["paired"] = check_reports(rt, report, *reports)
    return report


def _audit_checkpoint(store, run, report, inventory):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    report["checkpoint"] = audit_checkpoint(store, run, report["head"], report["root"])
    if inventory:
        from tools.rng_v3.fax_logs import inspect_logs

        report["logs"] = inspect_logs(store, run, report)


def _owner(database):
    metadata = fax._resume_metadata(database)
    if not metadata:
        raise ValueError("Expected the retained benchmark database and metadata")
    return metadata["run_id"], metadata["branch_id"]


def accept(database, prefix=False, *, rollover=False, reports=None, logs=False):
    if reports is not None and (prefix or not rollover):
        raise ValueError("Paired reports require full rollover acceptance")
    database = database.absolute()
    owner = _owner(database)
    _configure_inspection()
    from beta_engine.experiment_gen2.l5store import L5Store

    stat = database.stat()
    inventory = logs or reports is not None
    with closing(L5Store.inspection_reader(str(database), owner[0], (stat.st_dev, stat.st_ino))) as store:
        version = store.db.execute("PRAGMA data_version").fetchone()
        report = _inspect_saved(store, owner, (prefix, rollover), reports)
        gc.collect()
        if not prefix or inventory:
            _audit_checkpoint(store, owner[0], report, inventory)
        report["audit"] = _replay(store, *owner, report["head"])
        _check_unchanged(store, version, owner, report)
    return report



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--prefix", action="store_true", help="Diagnostic only. Cannot attest a season.")
    parser.add_argument("--rollover", action="store_true", help="Require the S2 clock and S2 W1 at completion.")
    parser.add_argument("--logs", action="store_true", help="Count actual Saved logs. Implied by --reports.")
    parser.add_argument("--reports", type=Path, nargs=2, metavar=("CLOSING", "ROLLOVER"),
                        help="Bind both benchmark JSON reports to this S2 W1 database before Replay.")
    args = parser.parse_args()
    pair = [json.loads(path.read_text(encoding="utf-8")) for path in args.reports] if args.reports else None
    result = accept(args.db, args.prefix, rollover=args.rollover, reports=pair, logs=args.logs)
    print(json.dumps(result, sort_keys=True))
