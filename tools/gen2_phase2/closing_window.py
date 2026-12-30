"""Size of the open event window for each week of a played season, and what a tighter closing would keep.

    python -m tools.gen2_phase2.closing_window CAREER.sqlite

Read-only. ``kept`` is the window of closing policy v1: no Edition may be split
between closed and open events, so overlapping Editions hold one another.
``needed`` starts at the first slot of an Edition that is still being played.
"""
import argparse
from contextlib import closing
import json
import sqlite3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import CP_KEY

    with closing(sqlite3.connect(args.db)) as db:
        headers = [json.loads(row[0]) for row in db.execute("SELECT header FROM l5_revisions ORDER BY sequence")]
    facts, windows, first, last = {}, {}, {}, {}
    with closing(L5Store(args.db, run_id=headers[-1]["run_id"])) as store:
        for header in headers:
            window = store.get_json(header["components"][CP_KEY])["seqs"]["cp.events"]["window"]
            for digest in window:
                if digest in facts:
                    continue
                raw = store.get_utf8_bytes(digest)
                event = json.loads(raw)
                week = event["week"] if "authorities" in event else event["advance"]["target_week"]
                at = (week["season_index"], week["week"])
                facts[digest] = at, len(raw)
                for authority in event.get("authorities", ()):
                    edition = authority["edition"]["edition_id"]
                    first[edition], last[edition] = min(first.get(edition, at), at), max(last.get(edition, at), at)
            if window:
                windows[max(facts[d][0] for d in window)] = window  # the last revision of the week stays
    print("season week  kept from  needed from   kept MB  needed MB")
    for now, window in sorted(windows.items()):
        needed = min([now, *(first[e] for e in first if first[e] <= now <= last[e])])
        size = [sum(facts[d][1] for d in window if facts[d][0] >= start) / 1e6 for start in ((-1, 0), needed)]
        oldest = min(facts[d][0] for d in window)
        print(f"{now[0]:6d} {now[1]:4d}  {oldest[1]:9d}  {needed[1]:11d}  {size[0]:8.0f}  {size[1]:9.0f}")


if __name__ == "__main__":
    main()
