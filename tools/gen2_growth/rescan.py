"""Time the scan that every batch of past Finals makes again while a career opens.

    SQUASH_GEN2_PROFILE=fast python -m tools.gen2_growth.rescan CAREER.sqlite [--rounds 5]

The engine proves four past Finals at a time. Each batch reads all transitions
and passes over all receipts first. This probe opens the career normally, then
enters the same function again for 2, 3 and 4 past Finals. Everything it could
learn is known by then, so what remains is the cost of one further batch:
a part per Finals, which is needed work, and a part per past season, which
repeats. Use a private copy; nothing is written.
"""

import argparse
import json
import statistics
import time
from contextlib import closing
from pathlib import Path


def measure(career, rounds):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.native_finals_admission import _archive_batch
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    meta = json.loads(career.with_suffix(".meta.json").read_text())
    rows = []
    with closing(L5Store(career, run_id=meta["run_id"])) as store:
        with closing(L5Runtime.open(store, meta["run_id"], meta["branch_id"])) as rt:
            pilot = rt.native_qmain
            past = [spec for spec in pilot.all_finals if rt.state.week.ordinal > spec.week.ordinal]
            for size in range(2, min(4, len(past)) + 1):
                spent = []
                for _ in range(rounds + 1):
                    start = time.perf_counter()
                    with _archive_batch(rt, pilot, past[-size:]) as archive:
                        spent.append(time.perf_counter() - start)
                        if archive is None:
                            raise RuntimeError("The engine did not use its batch here")
                rows.append({"seasons": len(past), "finals": size, "wall_s": round(statistics.median(spent[1:]), 4),
                             "all_s": [round(value, 4) for value in spent]})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("career", type=Path)
    parser.add_argument("--rounds", type=int, default=5)
    options = parser.parse_args()
    print(json.dumps(measure(options.career.resolve(), options.rounds)))


if __name__ == "__main__":
    main()
