"""Reproduce the FAX5 aggregate from the exact published artifact. No DB access."""

import hashlib
import itertools
import json
import sys
import zipfile
from pathlib import Path

from fixtures import I1

SHA = "55cc76eada2b0c484d81d68b1d7d87d9343dadf6fe7d5d9e086a1de64057496a"


def read(path):
    if (
        path.stat().st_size != 10541
        or hashlib.sha256(path.read_bytes()).hexdigest() != SHA
    ):
        raise ValueError("not artifact 18282813937")
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("CRC")
        rows = [
            json.loads(archive.read(f"metrics/season-{i:02}.json")) for i in range(6)
        ]
        report = json.loads(archive.read("metrics/report-366.json"))
        process = json.loads(archive.read("metrics/process-366.json"))
    for i, row in enumerate(rows):
        if row["season"] != i or row["sha"] != I1 or row["complete"] is not (i > 0):
            raise ValueError("season provenance")
        row["signed_main_minus_dbstat"] = row["db_bytes"] - sum(
            t["bytes"] for t in row["tables"].values()
        )
    integrity, sqlite = report["integrity"], report["sqlite"]
    if [integrity["final_head_id"], integrity["final_head_root"]] != rows[-1][
        "head"
    ] or rows[-1]["db_bytes"] != sqlite["db_bytes_before_checkpoint"]:
        raise ValueError("S5 checkpoint mismatch")
    counts = report["sporting_counts"]
    deltas = [b["db_bytes"] - a["db_bytes"] for a, b in itertools.pairwise(rows[1:])]
    growth = rows[-1]["db_bytes"] - rows[1]["db_bytes"]
    blob = (
        rows[-1]["tables"]["l5_blobs"]["bytes"] - rows[1]["tables"]["l5_blobs"]["bytes"]
    )
    ranges = {
        n: [
            (rows[-1]["db_bytes"] + delta * (n - 5)) / 2**30
            for delta in (min(deltas), growth / 4, max(deltas))
        ]
        for n in (10, 25, 50, 100)
    }
    return {
        "schema": "u.fax.v1",
        "engine": I1,
        "wrapper": "FAIL",
        "process_returncode": process.get("returncode"),
        "workflow_head": "b4b75efc2269622960ed8e90624b6e6f9135d9fb",
        "run": 52846958979,
        "artifact": 18282813937,
        "sha256": SHA,
        "matches": counts["persisted_matches_played"],
        "editions": counts["ordinary_editions_confirmed"]
        + counts["finals_editions_confirmed"],
        "sqlite": sqlite,
        "growth_bytes": growth,
        "blob_family_growth_bytes": blob,
        "observed_deltas_bytes": deltas,
        "linear_sensitivity_gib": ranges,
        "rows": [
            {
                k: row[k]
                for k in (
                    "season",
                    "complete",
                    "db_bytes",
                    "wal_peak_bytes",
                    "tables",
                    "signed_main_minus_dbstat",
                )
            }
            for row in rows
        ],
    }


if __name__ == "__main__":
    print(json.dumps(read(Path(sys.argv[1])), indent=2))
