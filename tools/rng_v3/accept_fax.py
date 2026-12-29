"""Read-only acceptance of a locally generated v3 FAX v0.3 database."""

import argparse
from contextlib import closing
from dataclasses import dataclass
import gc
import json
import os
from pathlib import Path

from tools import bench_fax_v03_full_season as fax


@dataclass(frozen=True)
class _Scope:
    name: str
    season_count: int
    final_week: tuple[int, int] | None = None


_SEASON = _Scope("one-reference-season", 2, (1, 61))
_ROLLOVER = _Scope("one-reference-season-and-rollover", 3, (2, 1))
_SCOPES = {
    # Diagnostic prefixes can belong to either original calendar.
    (True, False): _Scope("prefix-only", 2),
    (True, True): _Scope("prefix-only", 3),
    (False, False): _SEASON,
    (False, True): _ROLLOVER,
}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _check_profile(rt, season_count):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2 import native_creation

    clock = RunCalendar.fax_default(start_year=2030, season_count=season_count)
    document = fax.build_fax_v03_portfolio_document(
        fax.load_fax_v03_design(), clock, target_season_index=1, chronological_closure=False)
    pilot = native_creation._read_edition_document(document.entities, clock, document.explicit_scope)
    fax._check_frozen_configuration(rt, pilot=pilot, clock=clock, players=1040, seed=2030001)
    policy = (rt.world.weekly_rng, rt.world.numerics)
    _require(policy == ("sport-rng.v3", "sport-math.v3.candidate.1"), "Wrong sporting contract for FAX acceptance")
    command = rt.summary["facts"]["native_creation"]["command"]
    _require(command.get("cohort_target") is None, "Use the reference opening without optional additional cohorts")


def _check_publication(week, ranking, expected):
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


def _inspect(rt, scope):
    _check_profile(rt, scope.season_count)
    week = rt.state.week
    position = (week.season_index, week.week)
    rollover = scope is _ROLLOVER
    ordinals = (week.ordinal - 1, week.ordinal) if rollover else (week.ordinal,)
    rankings = rt.rankings_at(ordinals)
    ranking = rankings.get(week.ordinal)
    closing_rank = rankings.get(week.ordinal - 1) if rollover else None
    finals = fax._saved_finals_summary(rt)
    counts = fax._saved_ordinary_counts(rt, finals)
    report = dict(
        scope=scope.name, week=position, head=rt.head_id, root=rt.head_root,
        portfolio_fingerprint=rt.native_qmain.fingerprint,
        closing_ranking=closing_rank.fingerprint if closing_rank else None,
        ordinary=counts, finals=finals, ranking=ranking.fingerprint if ranking else None,
    )
    if scope.final_week is not None:
        _check_publication(position, report["ranking"], scope.final_week)
        _check_results(counts, finals)
    if rollover:
        _require(report["closing_ranking"] is not None, "Missing S1 closing ranking")
    return report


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


def _inspect_saved(store, owner, scope, reports):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Runtime.open(store, *owner)) as rt:
        report = _inspect(rt, scope)
        if reports is not None:
            from tools.rng_v3.fax_reports import check_reports

            report["paired"] = check_reports(rt, report, *reports)
    return report


def _audit_checkpoint(store, run, report, logs):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    report["checkpoint"] = audit_checkpoint(store, run, report["head"], report["root"])
    if logs:
        from tools.rng_v3.fax_logs import inspect_logs

        report["logs"] = inspect_logs(store, run, report)


def _owner(database):
    metadata = fax._resume_metadata(database)
    if not metadata:
        raise ValueError("Expected the retained benchmark database and metadata")
    return metadata["run_id"], metadata["branch_id"]


@dataclass(frozen=True, kw_only=True)
class _Requirements:
    """Resolve the calendar and mandatory proofs before opening a file."""

    rollover: bool = False
    reports: tuple[dict, dict] | None = None
    logs: bool = False

    def scope_for(self, prefix):
        scope = _SCOPES[bool(prefix), bool(self.rollover)]
        if self.reports is not None:
            _require(scope is _ROLLOVER, "Paired reports require full rollover acceptance")
        return scope

    @property
    def inventory(self):
        return self.logs or self.reports is not None


def accept(database, prefix=False, **options):
    """Inspect a retained database with the keyword-only requirements above."""
    required = _Requirements(**options)
    scope = required.scope_for(prefix)
    database = database.absolute()
    owner = _owner(database)
    _configure_inspection()
    from beta_engine.experiment_gen2.l5store import L5Store

    stat = database.stat()
    with closing(L5Store.inspection_reader(str(database), owner[0], (stat.st_dev, stat.st_ino))) as store:
        version = store.db.execute("PRAGMA data_version").fetchone()
        report = _inspect_saved(store, owner, scope, required.reports)
        gc.collect()
        if scope.final_week is not None or required.inventory:
            _audit_checkpoint(store, owner[0], report, required.inventory)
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
    pair = tuple(json.loads(path.read_text(encoding="utf-8")) for path in args.reports) if args.reports else None
    result = accept(args.db, args.prefix, rollover=args.rollover, reports=pair, logs=args.logs)
    print(json.dumps(result, sort_keys=True))
