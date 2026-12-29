"""Time the parts of one Week or Season transition of an opened Saved career.

    python -m tools.gen2_phase2.transition_probe COPY.sqlite [--save] [--profile PREFIX]

COPY must stand at the end of a Week with nothing pending. ``--save`` appends
one revision to it, so work on your own copy. Switches come from the environment.
"""
import argparse
from contextlib import closing
import cProfile
import json
import resource
import sqlite3
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("db")
parser.add_argument("--save", action="store_true")
parser.add_argument("--profile")


def main():
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand, CalendarTourCommit
    from beta_engine.experiment_gen2 import native_entry_portfolio
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0])
    run, branch = header["run_id"], header["branch_id"]
    report = {}

    def part(name, call):
        profile = cProfile.Profile() if args.profile else None
        wall, cpu = time.perf_counter(), time.process_time()
        if profile:
            profile.enable()
        result = call()
        if profile:
            profile.disable()
            profile.dump_stats(f"{args.profile}.{name}.pstats")
        report[name] = [round(time.perf_counter() - wall, 2), round(time.process_time() - cpu, 2)]
        return result

    with closing(L5Store(args.db, run_id=run)) as store:
        with closing(part("open", lambda: L5Runtime.open(store, run, branch, pointer=branch))) as rt:
            week = rt.state.week
            report["week"] = week.ordinal
            pending = native_entry_portfolio.pending(rt)
            if pending:
                raise SystemExit(f"{pending['stage']} is pending, play it first")
            season = week.week == rt.state.calendar.weeks_per_year if hasattr(rt.state, "calendar") else week.week == 61
            action = "season-transition" if season else "transition"
            report["action"] = action
            view = part("view", rt.tour_view)
            command = CalendarTourCommand(
                command_id=f"{action}-o{week.ordinal}", action=action, edition_id=None, data={},
                expected_saved_head=view["saved_head_revision_id"],
                expected_checkpoint_fingerprint=view["checkpoint_fingerprint"],
                expected_tour_fingerprint=view["tour_fingerprint"],
                seed=231, operator_label="FAX v0.3 Benchmark", audit_reason=f"FAX v0.3 native benchmark: {action}",
            )
            preview = part("preview", lambda: rt.preview_payload(command))
            part("execute", lambda: rt.execute(CalendarTourCommit(
                command=command, expected_preview_fingerprint=preview["preview_fingerprint"], explicit_confirmation=True)))
            if args.save:
                part("save", lambda: rt.save(f"rev-{int(rt.head_id.split('-')[-1]) + 1:06d}"))
                report["root"] = rt.head_root
    report["peak_mib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    print(json.dumps(report))


if __name__ == "__main__":
    main()
