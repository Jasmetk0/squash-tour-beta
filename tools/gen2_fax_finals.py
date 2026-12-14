"""Audit an unmodified v5 checkpoint. Never submit the projected field to the Tour."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
import tempfile

from tools.gen2_fax_regular import (
    REPORT, ROOT, SOURCE, STORE, L5Runtime, L5Store, fixed_ids, log, pending_entry,
    proposal, sha, state_hashes,
)
from tools.gen2_fax_fixed_trial import fixed_opening
from tools.gen2_fax_finals_race import project, selection
from tools.gen2_fax_finals_source import FINALS, LAST, REGULAR, seed_calendar
from beta_engine.experiment_gen2.l5audit import lineage

# Runner 49181250025. Reproduction checks the logical history even if SQLite
# pagination differs. No compacted checkpoint, regenerated ID or repaired draw.
ROOTS = {
    5: "1461bab8d1d139861d91a821568a97138ff9c67aa363f3ce0bdedca1a681224a",
    13: "a8ec370bf591e1ee54545f501a27bafdfca303f6aa74e9c6485f57ea66efc9fe",
    60: "6121e4e03adef59f132b3c713636e7d60593975ca3eb5bc5b87ede0e846e7adb",
}
FINAL_HEAD = "gen2-saved-ec7b64c2081a5c3fb401b50b1a4f597e"
FINAL_BYTES = "6e0ccbc6420eeee0545b088107d521ddeb5554f322b703abc96cd5cc17603cae"


def check_lineage(rt, through, migration, weeks):
    if (rt.head_root, rt.state.week.ordinal) != (ROOTS[through], through):
        raise ValueError("Wrong pinned Saved root or current week")
    if rt.state.week != rt.cp.week or rt.state.week.season_index != 0:
        raise ValueError("Expected the first complete calendar prefix")
    if [row["week"] for row in weeks] != list(range(3, through + 1)):
        raise ValueError("Expected all v5 regular weeks in order")
    if state_hashes(rt) != weeks[-1]["new_state"] or len(rt.cp.players) != 1000:
        raise ValueError("Unrecognized v5 roster or state")
    chain = lineage(rt.store, rt.run_id, rt.branch_id)
    expected = [migration, *fixed_opening()]
    for row in weeks:
        recorded = row["revision_ids"]
        if not recorded or list(fixed_ids(row["week"]))[:len(recorded)] != recorded:
            raise ValueError("Wrong Save inputs")
        expected.extend(recorded)
        if chain[len(expected) - 1] != (recorded[-1], row["new_state"]["root"]):
            raise ValueError("Week is not a prefix of this Saved head")
    if expected != [rid for rid, _ in chain]:
        raise ValueError("Unexpected history before or after regular play")
    steps = sum(len(rt.store.read_header(rt.run_id, rid, root)["steps"]) for rid, root in chain[1:])
    if through == 60 and (rt.head_id, len(chain) - 1, steps) != (FINAL_HEAD, 330, 722):
        raise ValueError("Expected the full v5 W61 opening lineage")
    return {
        "head": rt.head_id, "root": rt.head_root,
        "commands": steps, "revisions_after_migration": len(chain) - 1,
    }


def verify_blocked(rt):
    """Check that the unsupported last Entry cannot be bypassed through Preview."""
    if any(rt.history_edition(eid) is not None for eid in (LAST, FINALS)):
        raise ValueError("Unexpected final authority")
    pending = pending_entry(rt)["pending_opening_entry"]
    if pending["week"] != 61 or pending["supported"]:
        raise ValueError("Unexpected support for the regular v5 closing week")
    before = state_hashes(rt), rt.draft_link, rt.draft_version
    rejected = {}
    for action in ("next-slot", "season-transition"):
        try:
            rt.preview(proposal(rt, action, f"v5-required-entry-{action}"))
        except ValueError as exc:
            if str(exc) != "Resolve the simultaneous W61 opening Entry operations first":
                raise
            rejected[action] = str(exc)
        else:
            raise AssertionError(f"Unresolved W61 allowed {action}")
        if before != (state_hashes(rt), rt.draft_link, rt.draft_version) or rt.pending:
            raise AssertionError("Rejected closure changed its source state")
    rt._check_head()
    return rejected


def inspect(rt, seed, migration, weeks, through):
    history = check_lineage(rt, through, migration, weeks)
    race, played, candidate = project(rt, seed, min(through + 1, 60))
    for row in weeks:
        for eid, value in row["results"].items():
            if played[eid]["fingerprint"] != value:
                raise ValueError(f"{eid} differs from weekly terminal evidence")
    result = {
        "schema": "v5_finals_prerequisites.v1", "history": history, "calendar": seed,
        "open_week": through + 1, "season_count": rt.clock.season_count,
        "diagnostic_projection": candidate, "finals_played": False, "season_transition": False,
        "approved_field": False, "official_race_frozen": False,
    }
    if through == 60:
        if candidate["publication"] != "1ea3c13ad2a93a17493e7f13f08cbcce14a0d0a414934238d2717cffb1e3ce68":
            raise ValueError("Wrong W60 cutoff publication")
        if set(played) != set(REGULAR) or candidate["excluded_late"] != [REGULAR[-1]]:
            raise ValueError("The test cutoff must include only 001–078")
        if race.eligible_result_count != 3432:
            raise ValueError("Expected exactly 39 Gold and 39 Platinum fields")
        result["expected_rejections"] = verify_blocked(rt)
        field = selection(rt, race, played)
        candidate["field"] = field.fingerprint
        candidate["qualification"] = [
            {"seed": p.seed, "race_rank": p.race_rank, "points": p.race_points,
             "source": p.qualification_source, "direct": list(p.direct_entry_event_ids)}
            for p in field.participants
        ]
        entrants = {p.player_id for p in field.participants}
        # Only the order. No invented withdrawal, availability or acceptance.
        candidate["next_race_ranks"] = [p.rank for p in race.rows if p.player_id not in entrants][:3]
    return result


def run(through):
    run_id, branch, migration, seed = seed_calendar(SOURCE)
    original = sha(STORE)
    wal = Path(f"{STORE}-wal")
    if wal.exists() and wal.stat().st_size:
        raise ValueError("Close and checkpoint the diagnostic copy before inspection")
    with tempfile.TemporaryDirectory() as work:
        database = Path(work) / "copy.db"
        shutil.copyfile(STORE, database)
        if sha(database) != original:
            raise ValueError("Snapshot changed while copying")
        with closing(L5Store(database, run_id=run_id)) as store:
            if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Invalid SQLite checkpoint")
            with closing(L5Runtime.open(store, run_id, branch, semantic=True)) as rt:
                result = inspect(rt, seed, migration, json.loads(REPORT.read_text())["weeks"], through)
            if store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() != (0,):
                raise ValueError("Unexpected draft")
    if sha(STORE) != original:
        raise ValueError("Original v5 input changed")
    result["database"] = original
    if through == 60:
        result["same_database_sha256"] = original == FINAL_BYTES
    name = "finals-080.json" if through == 60 else f"finals-check-w{through}.json"
    (ROOT / name).write_text(json.dumps(result, indent=2))
    log("FINALS_PREREQUISITES", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, choices=ROOTS, default=60)
    run(parser.parse_args().through)
