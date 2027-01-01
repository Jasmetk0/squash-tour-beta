"""Measure the additional effect of UB1 for small UC4 fallback objects only."""

import json
import os
import sys
from contextlib import closing
from pathlib import Path

import capsule as c
import oracle


def verify(source, directory):
    directory.mkdir()
    sha = c.validate(source)
    pack = directory / "hybrid.ulab"
    rebuilt = directory / "hybrid.sqlite"
    control = c.pack(source, pack, "hybrid", verified=sha)
    # Force reference decoder for the entire restoration.
    os.environ.pop("U_NATIVE", None)
    os.environ.pop("U_ENCODER", None)
    c.unpack(pack, rebuilt, control["sha256"])
    exact = oracle.compare(source, rebuilt)
    c.check(exact["repacked"] == 0, "stock envelope")
    with closing(c.connect(pack)) as db:
        links = [
            row[0][8:40].hex()
            for row in db.execute(
                "SELECT body FROM u_bodies WHERE substr(body,1,4)=x'55554231'"
            )
        ]
        c.check(len(links) == control["dependent"], "link count")
        extra = sum(len(c.body(db, "u_bodies", k)) for k in links)
    return {
        "schema": "u.hybrid.v1",
        "source_sha256": sha,
        "controls": [control],
        "exact": exact,
        "anchor_bytes_uncached": extra,
        "anchors": len(set(links)),
        "continuation": oracle.verify(source, rebuilt),
    }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
