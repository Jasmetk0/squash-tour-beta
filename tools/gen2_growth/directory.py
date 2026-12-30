"""Time what every week transition reads again from the closed ranking inputs.

    python -m tools.gen2_growth.directory CAREER.sqlite [--rounds 7]

``closed_ranking._projection`` proves the complete directory and every stored
body of a closed sequence again before each transition, by design. This probe
runs the same reader on a closed career without playing it: it opens only the
sequence, not the career. The first round is dropped, the median of the others
is reported, together with the share of the bodies and of the directories.
"""

import argparse
import json
import sqlite3
import statistics
import time
from contextlib import closing
from pathlib import Path


def measure(career, rounds):
    from beta_engine.experiment_gen2 import k27
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store

    configure_internal_runtime()
    run_id = json.loads(career.with_suffix(".meta.json").read_text())["run_id"]
    with closing(sqlite3.connect(f"file:{career}?mode=ro&immutable=1", uri=True)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0])
    rows = {}
    with closing(L5Store(career, run_id=run_id)) as store:
        for name, closed in sorted(store.get_json(header["summary"])["closed"].items()):
            seq = ClosedSeq(name, closed["base"], closed["pages"], closed["tail"])
            directory, bodies = [], []
            for _ in range(rounds + 1):
                start = time.perf_counter()
                keys = k27._directory_digests(seq, store)
                middle = time.perf_counter()
                if name == "tour.results":
                    for first in range(0, len(keys), 500):
                        store.get_blobs(keys[first:first + 500])
                directory.append(middle - start)
                bodies.append(time.perf_counter() - middle)
            rows[name] = {"elements": len(keys), "directory_ms": round(1000 * statistics.median(directory[1:]), 3),
                          "bodies_ms": round(1000 * statistics.median(bodies[1:]), 3) if name == "tour.results" else None}
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("career", type=Path)
    parser.add_argument("--rounds", type=int, default=7)
    options = parser.parse_args()
    print(json.dumps(measure(options.career.resolve(), options.rounds), indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
