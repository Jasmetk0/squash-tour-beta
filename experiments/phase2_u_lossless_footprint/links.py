"""Price one extra dependency. Compare the same affected keys on UC4 and hybrid."""

import json
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import bench
import capsule as c


def dependent(path):
    with closing(c.connect(path)) as db:
        return [
            r[0]
            for r in db.execute(
                "SELECT digest FROM u_bodies WHERE substr(body,1,4)=x'55554231' ORDER BY digest"
            )
        ]


def worker(wide, hybrid, mode):
    keys = dependent(hybrid)
    with closing(c.connect(wide if mode == "wide" else hybrid)) as db:
        c.check(c.info(db) == mode, "capsule mode")

        def batch():
            return [c.read(db, k, mode) for k in keys]

        rows, first = bench.measure(batch)
        warm = []
        for _ in range(10):
            data, elapsed = bench.measure(batch)
            c.check(data == rows, "unstable read")
            warm.append(elapsed)
        return {
            "mode": mode,
            "count": len(keys),
            "bytes": sum(map(len, rows)),
            "first": first,
            "warm": warm,
        }


def series(wide, hybrid, wide_report, hybrid_report):
    a, b = [json.loads(path.read_text()) for path in (wide_report, hybrid_report)]
    c.check(a["source_sha256"] == b["source_sha256"], "mixed source")
    for path, case in ((wide, a), (hybrid, b)):
        c.check(c.checksum(path) == case["controls"][0]["sha256"], "identity")
    keys = dependent(hybrid)
    c.check(
        0 < len(keys) == b["controls"][0]["dependent"], "empty or incomplete selection"
    )
    with closing(c.connect(wide)) as left, closing(c.connect(hybrid)) as right:
        for key in keys:
            c.check(
                c.read(left, key, "wide") == c.read(right, key, "hybrid"),
                "different canonical bytes",
            )
    observations = []
    for arm in "AAABBABAAB":
        command = [
            sys.executable,
            __file__,
            "worker",
            wide,
            hybrid,
            "wide" if arm == "A" else "hybrid",
        ]
        observations.append(json.loads(subprocess.check_output(command)))
    summary = {}
    for mode in ("wide", "hybrid"):
        selected = [r for r in observations[2:] if r["mode"] == mode]
        summary[mode] = {
            "first": bench.stats([r["first"]["wall_ms"] for r in selected]),
            "warm": bench.stats(
                [sum(t["wall_ms"] for t in r["warm"]) / 10 for r in selected]
            ),
        }
    return {
        "schema": "u.links.v1",
        "source_sha256": a["source_sha256"],
        "observations": observations,
        "summary": summary,
    }


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        result = worker(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
    else:
        result = series(*(Path(p) for p in sys.argv[1:]))
    print(json.dumps(result, indent=2))
