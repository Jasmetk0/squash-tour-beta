"""Play and confirm the live-entry Draw 008 from the audited W5 checkpoint."""

import argparse
from contextlib import closing
import json
from pathlib import Path

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from beta_engine.experiment_gen2.saved_draw import first_receipt
from experiment_gen2_admin_opt_in_acceptance import serve_migrated_store
from experiment_gen2_fax_008_w2 import BRANCH, HEAD, OPENING, PATH, RUN
from experiment_gen2_fax_008_w5 import command, play_week
from experiment_gen2_fax_saved_draw_probe import backup, request, require


def verify(database, directory, report):
    copy = directory / "gen2-l5-w7.db"
    backup(database, copy)
    with closing(L5Store(copy, run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
            require(runtime.summary["facts"]["migrated_from"]["revision_id"] == HEAD,
                    "Unexpected migration ancestor")
            require(runtime.state.week.week == 5 and runtime.state.slot_cursor == 0,
                    "Expected the original Saved W5 position")
            authority = runtime.history_edition(OPENING)
            require(authority is not None and not authority.result_confirmed, "008 Draw is missing or already played")
            draw = authority.draw
            archived = first_receipt(runtime).model_dump(mode="json")
            report["w5_head"] = runtime.head_id
            report["original_draw_hash"] = draw.fingerprint
            report["original_receipt_hash"] = canonical_hash(archived)
        baseline = len(store.read_header(RUN, *store.branch_head(RUN, BRANCH))["steps"])
        require(baseline == 1, "The W5 revision must contain only the last Draw adoption")

    with serve_migrated_store(copy, run_id=RUN, branch_id=BRANCH) as (base, pid):
        url = base + PATH + "/calendar-tour"
        view = request(report, "w5_open", url, 200)
        require(view["saved"] and view["saved_head_revision_id"] == report["w5_head"], "Wrong Saved W5")
        view = play_week(url, view, report, 5)
        require(view["state"]["week"]["week"] == 6 and view["saved"], "W6 transition did not save")
        require(view["next_slot"] and {m["edition_id"] for m in view["next_slot"]["matches"]} == {OPENING},
                "W6 is not scheduled to play 008")
        view = play_week(url, view, report, 6)
        require(view["state"]["week"]["week"] == 7 and view["saved"], "W7 transition did not save")
        report["w7_head"] = view["saved_head_revision_id"]

    with serve_migrated_store(copy, run_id=RUN, branch_id=BRANCH) as (base, restarted_pid):
        require(pid != restarted_pid, "Restart did not open a new process")
        url = base + PATH + "/calendar-tour"
        view = request(report, "w7_restart", url, 200)
        require(view["saved"] and view["saved_head_revision_id"] == report["w7_head"], "Saved W7 was lost")
        expected = {"saved_draw_required:FAX-ACCEPT-WT-009", "saved_draw_required:FAX-ACCEPT-WT-010"}
        require(expected <= set(view["transition_blockers"]), "Missing W7 Draws must block further play")
        bad = request(report, "w7_missing_draws", url + "/preview", 409, command(view, "next-slot", "w7-early-slot"))
        require("FAX-ACCEPT-WT-009" in str(bad) and "FAX-ACCEPT-WT-010" in str(bad), "Wrong W7 refusal")
        recovered = request(report, "w7_historic_retry", url + "/execute", 201, archived["request"])
        require(recovered == archived["result"], "Restart changed the original 008 Entry receipt")

    with closing(L5Store(copy, run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
            completed = runtime.history_edition(OPENING)
            require(completed.draw == draw and completed.result_confirmed and completed.tournament_fingerprint,
                    "008 completion does not bind the original Draw")
            results = [r for r in runtime.ranking_results(runtime.state, runtime.cp, runtime.cp.week, runtime.clock)
                       if r.edition_id == OPENING]
            require(len(results) == 52 and len({r.player_id for r in results}) == 52,
                    "008 ranking result does not cover the full field")
            require(report["weeks"][6]["matches"] == 51, "008 did not play its 51 matches")
        audit = replay_audit(store, RUN, BRANCH, from_anchor=False)
        require(audit["head"] == report["w7_head"] and audit["steps"] > report["commands"], "Incomplete replay")
        report["replay"] = audit
        require(store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    report = {"weeks": {}, "commands": 0}
    try:
        verify(args.database, args.directory, report)
    finally:
        (args.directory / "fax-008-w6.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
