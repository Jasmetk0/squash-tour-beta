"""Recognized references across Saved weeks, seasons and branches. Never sum axes."""

import json
import sys
from contextlib import closing
from pathlib import Path

import account
import capsule as c


def inspect(path):
    report = account.report(path)
    c.check(report["complete"], "accounting prerequisite")
    with closing(c.connect(path)) as db:
        run = dict(db.execute("SELECT key,value FROM l5_meta"))["run_id"]
        sizes = dict(db.execute("SELECT digest,length(body) FROM l5_blobs"))
    stat = path.stat()
    axes = {name: {} for name in ("branch", "week", "season")}
    with closing(
        account.stock.L5Store.inspection_reader(
            str(path), run, (stat.st_dev, stat.st_ino), immutable=True
        )
    ) as store:
        refs = account.References(store)
        for rid, root in store.db.execute(
            "SELECT revision_id,root FROM l5_revisions ORDER BY rowid"
        ):
            header = store.read_header(run, rid, root)
            refs.revision(header)
            tour = refs.metadata(
                header["components"][account.TOUR_KEY], "manifest." + account.TOUR_KEY
            )
            at = tour["frame"]["week"]
            season = at["season_index"]
            for name, key in (
                ("branch", header["branch_id"]),
                ("week", (season, at["week"])),
                ("season", season),
            ):
                axes[name].setdefault(key, set()).update(refs.current)
    results = {}
    for name, groups in axes.items():
        seen = set()
        shared = set()
        gross = 0
        for group in groups.values():
            shared.update(group.intersection(seen))
            seen.update(group)
            gross += sum(sizes[k] for k in group)
        distinct = sum(sizes[k] for k in seen)
        results[name] = {
            "groups": len(groups),
            "distinct_referenced_bytes": distinct,
            "shared_objects": len(shared),
            "shared_stored_bytes": sum(sizes[k] for k in shared),
            "already_avoided_body_bytes": gross - distinct,
            "outside_recognized_graph_bytes": sum(sizes.values()) - distinct,
        }
    c.check(c.checksum(path) == report["main_sha256"], "source changed")
    return {
        "schema": "u.sharing.v1",
        "source_sha256": report["main_sha256"],
        "axes": results,
    }


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2))
